"""Combine photogrammetry, optional image marks, and conservative proposals."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from .compact import find_housings
from .geometry import align, triangulate, unit
from .infer import (
    decimate,
    fence_candidate,
    find_station,
    fit_legs,
    ground_candidates,
    observed_braces,
    peak,
    support_proposals,
    top_levels,
)
from .panels import face_hypotheses
from .photos import SurveyError
from .review import survey_id, write_review
from .scene import angle, dump_json, empty_site, identifier, load_json, sector, validate
from .stereo import clouds


def read_marks(path, cams):
    if path is None:
        return {"points": []}
    obj = load_json(path)
    if obj.get("survey") != survey_id(cams):
        raise SurveyError("Mark file does not match this reconstruction")
    ids = set()
    for mark in obj["points"]:
        name = identifier(mark["id"])
        if name in ids:
            raise SurveyError("Duplicate mark: " + name)
        ids.add(name)
        if mark["kind"] not in (
            "control",
            "ground",
            "apex",
            "tip",
            "boundary",
            "leg",
            "cabinet",
            "slab",
            "tray",
            "panel-bl",
            "panel-br",
            "panel-tl",
            "box",
            "dish",
            "unknown",
        ):
            raise SurveyError(f"Unknown type for {name}")
        if mark["kind"].startswith("panel-") or mark["kind"] in ("cabinet", "slab", "tray"):
            identifier(mark["group"])
    return obj


def resolve_marks(cams, marks, transform):
    groups = defaultdict(list)
    for mark in marks["points"]:
        if mark["kind"] == "control":
            continue
        try:
            pt, stats = triangulate(cams, mark["pixels"])
        except SurveyError as ex:
            raise SurveyError(mark["id"] + " / " + str(ex)) from ex
        groups[mark["kind"]].append(
            dict(id=mark["id"], group=mark.get("group"), p=transform.apply(pt), quality=stats)
        )
    for k in ("apex", "tip"):
        if len(groups[k]) > 1:
            raise SurveyError("Use a single " + k + " point.")
    if len(groups["boundary"]) in (1, 2):
        raise SurveyError("Mark at least three boundary corners.")
    return groups


def append_marks(site, points, origin):
    def rel(m):
        return m["p"] - origin

    if points["boundary"]:
        site["boundary"] = [rel(m)[:2].tolist() for m in points["boundary"]]
        site["boundary_source"] = "marked"
    for typ in ("box", "dish", "unknown"):
        for m in points[typ]:
            site["devices"].append(
                dict(
                    id=m["id"],
                    kind=typ,
                    status="marked",
                    center=rel(m).tolist(),
                    reference="pick",
                    evidence=m["quality"]["frames"],
                    measurement=m["quality"],
                )
            )
    for kind in ("cabinet", "slab", "tray"):
        groups = defaultdict(list)
        for m in points[kind]:
            groups[m["group"]].append(m)
        for key, rows in groups.items():
            corners = [rel(m)[:2].tolist() for m in rows]
            if kind == "tray" and len(corners) != 4:
                raise SurveyError(f"Mark four outside corners per straight tray segment: {key}")
            if len(corners) < (3 if kind == "cabinet" else 4):
                raise SurveyError(f"Too few marked corners for {kind} {key}")
            obj = dict(id=key, outline=corners, status="marked", evidence=[m["id"] for m in rows])
            if kind == "tray":
                v = np.array(corners)
                axis = unit(v[1] - v[0] + v[2] - v[3])
                site.setdefault("trays", []).append(dict(obj, axis=axis.tolist(), source="marked-outline"))
            else:
                site["footprints"].append(dict(obj, kind=kind))
    panels = defaultdict(dict)
    for part in ["bl", "br", "tl"]:
        for m in points["panel-" + part]:
            if part in panels[m["group"]]:
                raise SurveyError(f"Repeated {part} corner")
            panels[m["group"]][part] = m
    for name, marks in panels.items():
        if len(marks) != 3:
            raise SurveyError(f"Need bottom left, bottom right and top left for {name}")
        bl, br, tl = (rel(marks[k]) for k in ("bl", "br", "tl"))
        u, v = br - bl, tl - bl
        if abs(unit(u) @ unit(v)) > 0.24 or unit(v)[2] < 0.65:
            raise SurveyError(f"Check corner order and perpendicularity for {name}")
        n = unit(np.cross(u, v))
        az = angle(n)
        centre = (br + tl) * 0.5
        evidence = sorted(set().union(*(m["quality"]["frames"] for m in marks.values())))
        site["devices"].append(
            dict(
                id=name,
                kind="panel",
                status="marked",
                center=centre.tolist(),
                vertices=[v.tolist() for v in [bl, br, tl, tl + u]],
                width_m=float(np.linalg.norm(u)),
                height_m=float(np.linalg.norm(v)),
                azimuth_deg=az,
                tilt_deg=float(-np.degrees(np.arcsin(n[2]))),
                sector=sector(az),
                reference="front-face",
                evidence=evidence,
            )
        )


def dense_points(work, cams, fit, anchor, height, pairs):
    key = hashlib.sha256(
        (survey_id(cams) + str(pairs) + "stereo-v1").encode()
        + np.asarray([*fit.rotation.flat, fit.scale, *fit.translation, *anchor, height], dtype="<f8")
        .round(7)
        .tobytes()
    ).hexdigest()[:18]
    cache = work / ("dense-" + key + ".npz")
    if cache.exists():
        with np.load(cache, allow_pickle=False) as f:
            return f["points"]
    points = clouds(work, cams, fit, anchor, height + max(2.5, 0.09 * height), budget=pairs)
    np.savez_compressed(cache, points=points.astype(np.float32))
    return points


def survey_site(work: Path, name, marks_path=None, pairs=80, auto_panels=True, gnss_tolerance=1.5):
    cams = load_json(work / "cameras.json")
    marks = read_marks(marks_path, cams)
    fit, quality = align(cams, marks["points"], gnss_tolerance)
    groups = resolve_marks(cams, marks, fit)
    with np.load(work / "tracks.npz", allow_pickle=False) as f:
        sel = (f["views"] >= 3) & (f["error"] < 2) & (f["error"] >= 0)
        sparse = fit.apply(f["xyz"][sel])
    ground = [m["p"] for m in groups["ground"]]
    if ground and groups["apex"]:
        anchor = groups["apex"][0]["p"].copy()
        anchor[2] = np.median(np.asarray(ground)[:, 2])
        height = groups["apex"][0]["p"][2] - anchor[2]
    else:
        anchor, height = find_station(cams, fit, sparse)
    if not 2 < height < 400:
        raise SurveyError("Implausible height. Check units, control points and camera registration.")
    if groups["leg"]:
        if len(groups["leg"]) < 3:
            raise SurveyError("Mark at least three tower feet.")
        anchor[:2] = np.mean([p["p"][:2] for p in groups["leg"]], axis=0)
    dense = dense_points(work, cams, fit, anchor, height, pairs) if pairs else np.empty((0, 4))
    use = len(dense) > 600
    if use:
        threshold = 4 if len(dense) > 40000 else 2
        cloud = dense[dense[:, 3] >= threshold, :3].astype(float)
    else:
        cloud = sparse - anchor
    site = empty_site(name, "photo")
    radius = np.linalg.norm(cloud[:, :2], axis=1)
    if ground:
        dz = np.median(np.asarray(ground)[:, 2]) - anchor[2]
    elif use and ((radius < 4) & (abs(cloud[:, 2]) < 0.6)).sum() > 100:
        dz = peak(cloud[(radius < 4) & (abs(cloud[:, 2]) < 0.6), 2], 0.04, 0.005)
    else:
        dz = 0.0
    cloud[:, 2] -= dz
    anchor[2] += dz
    top, tip = top_levels(cloud, height - dz)
    if groups["apex"]:
        top = float(groups["apex"][0]["p"][2] - anchor[2])
    axes = fit_legs(cloud, top) if use else []
    center = np.mean([a[1] for a in axes], axis=0) if axes and not groups["leg"] else np.zeros(2)
    cloud[:, :2] -= center
    anchor[:2] += center
    site["top_m"] = top
    if tip:
        site["tip"] = [(np.asarray(pt) - np.r_[center, 0]).tolist() for pt in tip]
    if groups["tip"]:
        pt = groups["tip"][0]["p"] - anchor
        if pt[2] <= top:
            raise SurveyError("Tip must be above the body. Mark the body top separately.")
        site["tip"] = [[*pt[:2], top], pt.tolist()]
    bases = []
    for direction, o in axes:
        foot = np.array(o) - center
        bases.append((foot, foot + np.array(direction) * top))
    if groups["leg"]:
        # Preserve marked bases even without upper evidence; never invent an apex connection.
        if bases and len(bases) == len(groups["leg"]):
            available = list(bases)
            bases = []
            for pt in groups["leg"]:
                b = pt["p"][:2] - anchor[:2]
                j = int(np.argmin([np.linalg.norm(b - v) for v, _ in available]))
                _, u = available.pop(j)
                bases.append((b, u))
        else:
            bases = []
            for pt in groups["leg"]:
                site.setdefault("marked_feet", []).append(
                    dict(id=pt["id"], foot=(pt["p"][:2] - anchor[:2]).tolist())
                )
    for i, (base, cap) in enumerate(bases):
        site["legs"].append(
            dict(
                id=groups["leg"][i]["id"] if groups["leg"] else f"T{i + 1}",
                points=[[*base, 0], [*cap, top]],
                foot=base.tolist(),
            )
        )
    if use:
        site["members"] = observed_braces(cloud, site["legs"], top)
        if not groups["boundary"]:
            site["boundary"] = fence_candidate(cloud)
            if site["boundary"]:
                site["boundary_source"] = "candidate"
    radius = np.linalg.norm(cloud[:, :2], axis=1)
    near = cloud[(cloud[:, 2] > 0.22) & (cloud[:, 2] < 2.7) & (radius <= 7.35), :2]
    site["ground_points"] = decimate(near, 0.085, 3700)
    tower = cloud[
        (cloud[:, 2] > 0.85)
        & (cloud[:, 2] < top + 0.13)
        & (radius < np.where(cloud[:, 2] > 0.68 * top, 2.85, 2.10))
    ]
    site["tower_points"] = decimate(tower, 0.075, 5200)
    pending = []
    if auto_panels and not marks.get("manual_only"):
        site["devices"] = face_hypotheses(work, cams, fit, anchor, top)
        if use:
            added, pending = find_housings(
                work,
                cams,
                fit,
                anchor,
                top,
                site["devices"],
                dense[dense[:, 3] >= 6, :3] - np.r_[center, dz],
            )
            site["devices"].extend(added)
    quality["optional_candidates"] = len(pending)
    accepted = set(marks.get("include", []))
    options = [{"id": d["id"], "frames": d["evidence"]} for d in pending]
    rev = hashlib.sha256(json.dumps(options, sort_keys=True).encode()).hexdigest()
    if accepted and (marks.get("review_id") != rev or not accepted.issubset({x["id"] for x in pending})):
        raise SurveyError(
            "Review candidate IDs changed. Check the latest local review, then export marks again."
        )
    site["devices"].extend(x for x in pending if x["id"] in accepted)
    dump_json(work / "optional.json", pending)
    exclude = set(marks.get("exclude", []))
    site["devices"] = [d for d in site["devices"] if d["id"] not in exclude]
    append_marks(site, groups, anchor)
    if use and not marks.get("manual_only"):
        fg = dense[dense[:, 3] >= 6, :3] - np.r_[center, dz]
        site["mounts"] = support_proposals(fg, site["devices"])
        proposals = ground_candidates(fg, site["boundary"], [a["foot"] for a in site["legs"]])
        for candidate in proposals:
            if candidate["id"] in exclude:
                continue
            if any(
                a["kind"] == "cabinet"
                and np.linalg.norm(np.mean(a["outline"], axis=0) - candidate["center"]) < 0.55
                for a in site["footprints"]
            ):
                continue
            site["footprints"].append(candidate)
    for d in site["devices"]:
        if d["kind"] in ("panel", "short") and d["status"] == "candidate":
            reasons = []
            if not d.get("depth_m"):
                reasons.append("profile-depth-unresolved")
            if d.get("edge_residual_m", 1) > 0.025:
                reasons.append("weak-edge-fit")
            if min(abs(d["azimuth_deg"] - a) for a in (60, 180, 300)) < 4:
                reasons.append("near-sector-boundary")
            if reasons:
                d["angle_review"] = ",".join(reasons)
    quality.update(
        angle_review=[d["id"] for d in site["devices"] if d.get("angle_review")],
        support_candidates=len(site["mounts"]),
        registered_images=len(cams),
        tracks_selected=len(sparse),
        stereo_voxels=len(dense),
        stereo_pair_limit=pairs,
        leg_count=len(site["legs"]),
        inferred_diagonals=len(site["members"]),
        mark_errors={m["id"]: m["quality"] for g in groups.values() for m in g},
    )
    site["quality"] = quality
    site["notes"].append("Camera registration and silhouettes are estimates, not independent measurements.")
    if site.get("boundary_source") == "candidate":
        site["notes"].append("Rectangular perimeter is a geometric proposal, not a legal boundary.")
    if not site["devices"]:
        site["notes"].append("No reliable device proposals. Add multi-view marks before inventory use.")
    fit.translation = fit.translation - anchor
    ground_hints = [
        dict(id=p["id"], center=[*p["center"], p["height_m"]])
        for p in site["footprints"]
        if p.get("status") == "candidate"
    ]
    write_review(work, cams, site["devices"] + ground_hints, fit, pending)
    print(
        f"Model: {len(site['legs'])} fitted legs, {len(site['devices'])} mounted records; inspect candidates before use.",
        flush=True,
    )
    return validate(site)
