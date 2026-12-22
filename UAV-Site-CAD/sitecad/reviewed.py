"""Read an existing surveyed scene only after checking the complete photo set."""

from __future__ import annotations

import collections
import csv
import gzip
import itertools
import json
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

from .photos import EXTENSIONS, SurveyError
from .scene import empty_site, hull, validate
from .site_dimensions import measured_rails


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def check_photos(frames, source):
    ledger = read_csv(source / "Data" / "input_hashes.csv")
    refs = {
        row["编号"]: row["SHA256"].lower()
        for row in ledger
        if Path(row["相对路径"]).suffix.lower() in EXTENSIONS
        and row["编号"].startswith("P")
        and row["编号"][1:].isdigit()
    }
    supplied = {f.sha256: f.id for f in frames}
    if not refs or len(refs) != len(supplied) or set(refs.values()) != set(supplied):
        raise SurveyError(
            f"Reviewed model and photo set disagree ({len(refs)} expected, {len(supplied)} distinct supplied)."
        )
    return {k: supplied[v] for k, v in refs.items()}


def ends(s):
    half = np.array(s["B"])[:, 2] * s["h"] * 0.5
    return np.array(s["c"]) + np.array([-half, half])


def vertices(s):
    if "poly" in s:
        poly = s["poly"]
    elif s["tag"] == "rect":
        poly = list(itertools.product([s["w"] / 2, -s["w"] / 2], [s["t"] / 2, -s["t"] / 2]))
    elif "r" in s:
        poly = s["r"] * np.column_stack(
            [np.cos(np.arange(32) * np.pi / 16), np.sin(np.arange(32) * np.pi / 16)]
        )
    else:
        raise SurveyError("Unsupported reviewed solid: " + s["tag"])
    return (
        np.array([[x, y, z] for x, y in poly for z in (-s["h"] / 2, s["h"] / 2)]) @ np.array(s["B"]).T
        + s["c"]
    )


def import_survey(source, frames, name):
    refs = check_photos(frames, source)
    with gzip.open(source / "Rebuild/Config/resolved.json.gz", "rt", encoding="utf-8") as f:
        record = json.load(f)
    objects = {v["id"]: v for v in record["objects"]}
    if len(objects) != len(record["objects"]):
        raise SurveyError("Repeated inventory ID")
    site = empty_site(name, "reviewed-model")
    theta = np.radians(record["rotation"])
    transform = np.array([[np.cos(theta), -np.sin(theta), 0], [np.sin(theta), np.cos(theta), 0], [0, 0, 1]])

    def xyz(p):
        return np.asarray(p) @ transform.T

    def xy(p):
        return xyz(p)[..., :2]

    legs = collections.defaultdict(list)
    fence = []
    for key, obj in objects.items():
        group = obj["group"]
        solids = obj["solids"]
        if not solids:
            continue
        s = solids[0]
        if key.startswith("FENCE-"):
            pts = [xy(i["c"]).tolist() for i in solids if i.get("m") == "base"]
            if pts:
                fence.append((int(key.split("-")[-1]), pts))
        if group == "base" or key.startswith(("CAB-", "ELEC-")):
            kind = "slab" if key.startswith("SLAB-") else "base" if group == "base" else "cabinet"
            site["footprints"].append(
                dict(id=key, kind=kind, outline=hull(xy(vertices(s))).tolist(), center=xy(s["c"]).tolist())
            )
        if key.startswith("TRAY-"):
            site["routes"].extend(xy(ends(a)).tolist() for a in solids if a["h"] > 0.05)
            rails = [a for a in solids if a["tag"] == "C"]
            if len(rails) == 2:
                site["trays"].append(
                    measured_rails(key, [xy(ends(a)) for a in rails], [xy(vertices(a)) for a in rails])
                )
            else:
                site["notes"].append(f"{key}: side channel outlines unavailable; no outside width issued.")
        if group == "legs":
            legs[key.split("-")[1]].extend(xyz(ends(s)).tolist())
        if group == "web":
            site["members"].append(xyz(ends(s)).tolist())
        if group == "support":
            for a in solids:
                if a["tag"] in ("C", "pipe", "L") and a["h"] > 0.25:
                    site["members"].append(xyz(ends(a)).tolist())
        if group == "posts":
            site["mounts"].append(dict(id=key, points=xyz(ends(s)).tolist()))
        if key == "TIP":
            pts = np.concatenate([xyz(ends(a)) for a in solids[:2]])
            site["tip"] = [pts[np.argmin(pts[:, 2])].tolist(), pts[np.argmax(pts[:, 2])].tolist()]
        if key in ("LIGHT", "DOME-1", "DOME-2", "FREE-ARM", "BEACON", "STUB", "DECK-1", "DECK-2"):
            site.setdefault("accessories", []).append(dict(id=key, center=xyz(obj["center"]).tolist()))
            for a in solids:
                if a.get("h", 0) > 0.06 and "B" in a and (not key.startswith("DECK") or a["tag"] == "L"):
                    site["members"].append(xyz(ends(a)).tolist())
    if fence:
        fence.sort()
        site["boundary"] = [pts[0] for _, pts in fence]
        site["fence_posts"] = [p for _, pts in fence for p in pts]
        if "GATE" in objects:
            gates = xyz([a["c"] for a in objects["GATE"]["solids"] if "c" in a])[:, :2]

            def dist(i):
                return np.linalg.norm(
                    (np.array(fence[i][1][-1]) + fence[(i + 1) % len(fence)][1][0]) / 2
                    - np.median(gates, 0)
                )

            index = min(range(len(fence)), key=dist)
            site["gates"] = [[fence[index][1][-1], fence[(index + 1) % len(fence)][1][0]]]
    for leg, sections in sorted(legs.items()):
        pts = sorted(sections, key=lambda p: p[2])
        path = [p for i, p in enumerate(pts) if not i or p[2] - pts[i - 1][2] > 1e-4]
        base = objects.get("PAD-" + leg)
        if base is not None:
            foot = xy(base["solids"][0]["c"]).tolist()
        else:
            foot = path[0][:2]
        site["legs"].append(dict(id="T" + leg, points=path, foot=foot))
    site["top_m"] = max(
        (i["center"][2] + i["size"][2] / 2 for i in objects.values() if i["group"] == "legs"), default=None
    )
    equipment = read_csv(source / "Data/equipment.csv")
    for row in equipment:
        k = row["ID"]
        obj = objects.get(k)
        if not obj or obj.get("support") != row["抱杆"]:
            raise SurveyError("Unmatched device or support: " + k)
        center = xyz([float(row[q]) for q in ("X_m", "Y_m", "挂高_m")])
        if np.linalg.norm(xyz(obj["center"]) - center) > 0.003:
            raise SurveyError(f"{k}: centre differs from the surveyed model")
        points = xyz(np.concatenate([vertices(a) for a in obj["solids"]]))
        points = points[ConvexHull(points).vertices]
        kind = (
            "box"
            if obj["group"] == "radio"
            else "short"
            if k.startswith("FLAT-")
            else "dish"
            if k.startswith("MW-")
            else "panel"
        )
        az = float(row["方位_deg"]) % 360 if row["方位_deg"] else None
        tilt = float(row["机械下倾_deg"]) if row["机械下倾_deg"] else None
        if az is not None:
            normal = xyz([float(row["法线" + q]) for q in "XYZ"])
            check_az = np.degrees(np.arctan2(*normal[:2]))
            check_tilt = np.degrees(np.arctan2(-normal[2], np.linalg.norm(normal[:2])))
            if abs((check_az - az + 180) % 360 - 180) > 0.1 or tilt is None or abs(check_tilt - tilt) > 0.1:
                raise SurveyError(f"{k}: pose differs from the survey normal")
        evidence = [refs[q.strip()] for q in row["索引"].split("·") if q.strip() in refs]
        site["devices"].append(
            dict(
                id=k,
                kind=kind,
                center=center.tolist(),
                vertices=points.tolist(),
                width_m=float(row["局部宽_m"]),
                height_m=float(row["局部长_m"]),
                depth_m=float(row["局部厚_m"]),
                azimuth_deg=az,
                tilt_deg=tilt,
                electrical_deg=None,
                sector=(row["扇区"] or None) if kind in ("panel", "short") else None,
                support=row["抱杆"] or None,
                clip=row.get("夹具") or None,
                status="candidate" if kind in ("box", "short") else "reviewed",
                reference="housing",
                evidence=evidence,
            )
        )
    site["quality"] = {
        "method": "reviewed-model",
        "photo_hashes_verified": len(refs),
        "verified_device_count": len(equipment),
    }
    return validate(site)
