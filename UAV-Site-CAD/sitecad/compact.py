"""Candidate-only compact housings. No vendor or electrical identity is inferred."""

from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from .geometry import ray
from .scene import compass, dump_json, load_json


def small_boxes(path):
    import cv2 as cv

    src = cv.imdecode(np.fromfile(path, np.uint8), cv.IMREAD_COLOR)
    h, w = src.shape[:2]
    gray = cv.cvtColor(src, cv.COLOR_BGR2GRAY)
    sat = cv.cvtColor(src, cv.COLOR_BGR2HSV)[:, :, 1]
    k = cv.getStructuringElement(cv.MORPH_ELLIPSE, (5, 5))
    blur = cv.GaussianBlur(gray, (5, 5), 1.2)
    texture = cv.morphologyEx(blur, cv.MORPH_GRADIENT, k)
    output = []
    for t, limit in [(121, 20), (159, 30), (190, 40)]:
        mask = ((gray > t) & (sat < 85) & (texture < limit)).astype(np.uint8)
        m = cv.morphologyEx(mask, cv.MORPH_OPEN, k)
        m = cv.morphologyEx(m, cv.MORPH_CLOSE, np.ones((7, 5), np.uint8))
        contours = cv.findContours(m, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[-2]
        for co in contours:
            x, y, bw, bh = cv.boundingRect(co)
            if (
                not 23 < bh < h * 0.205
                or not 15 < bw < w * 0.17
                or bh > bw * 5
                or bw > bh * 2
                or len(co) < 8
            ):
                continue
            if min(x, y, w - x - bw, h - y - bh) < 2:
                continue
            area = cv.contourArea(co)
            rect = cv.minAreaRect(co)
            a, b = sorted(rect[1])
            if a < 12 or b < 24 or (b / a) > 4.5:
                continue
            fill = area / (a * b)
            if fill < 0.61:
                continue
            c, dim, theta = cv.fitEllipse(co)
            norm = area / (np.prod(dim) * np.pi / 4)
            a1 = np.deg2rad(theta)
            R = np.array([[np.cos(a1), np.sin(a1)], [-np.sin(a1), np.cos(a1)]])
            radius = np.linalg.norm(((co[:, 0] - c) @ R.T) / dim, axis=1)
            dev = np.std(radius - 0.5)
            kind = (
                "round"
                if dev < 0.024 and norm > 0.94 and min(dim) > 0.45 * max(dim) and fill < 0.84
                else "box"
            )
            if kind == "box" and (bw > bh * 1.15 or fill < 0.67):
                continue
            center = np.array(c if kind == "round" else rect[0])
            if any(
                np.linalg.norm(center - old[0]) < 0.21 * min(b, old[1]) and kind == old[2] for old in output
            ):
                continue
            output.append((center, b, kind))
    return output


def compact_rays(work, cams, fit, anchor, top):
    import cv2 as cv

    cv.setNumThreads(1)
    cache = work / "compact.json"
    if cache.exists():
        observations = load_json(cache)
    else:
        observations = {k: small_boxes(work / "images" / (k + ".jpg")) for k in cams}
        dump_json(cache, observations)
    rows = []
    keys = sorted(cams)
    if len(keys) > 180:
        keys = [keys[i] for i in np.linspace(0, len(keys) - 1, 180, dtype=int)]
    for k in keys:
        cam = cams[k]
        eye = fit.apply(cam["center"]) - anchor
        local = []
        for c, b, kind in observations[k]:
            v = fit.rotation @ ray(cam, c)
            t = -eye[:2] @ v[:2] / max(np.dot(v[:2], v[:2]), 1e-6)
            mid = eye + t * v
            size = b * t / cam["params"][0]
            if (
                t < 1
                or np.linalg.norm(mid[:2]) > 3.4
                or not 0.3 * top < mid[2] < top + 3
                or not 0.13 < size < 0.98
            ):
                continue
            local.append((k, eye, v, b / cam["params"][0], kind == "round"))
        rows.extend(sorted(local, key=lambda q: -q[-1])[:24])
    return rows


def intersections(origin, direction, sizes, top):
    """Capped batches avoid allocating a full N x N x 3 ray tensor."""
    result = []
    for start in range(0, len(direction), 48):
        dot = direction[start : start + 48] @ direction.T
        i, j = np.where((dot < 0.94) & (dot > -0.92))
        ok = i + start < j
        i = i[ok] + start
        j = j[ok]
        delta = origin[j] - origin[i]
        co = dot[i - start, j]
        u = (delta * direction[i]).sum(1)
        w = (delta * direction[j]).sum(1)
        ti = (u - co * w) / (1 - co**2)
        tj = (co * u - w) / (1 - co**2)
        s1 = ti * sizes[i]
        s2 = tj * sizes[j]
        left = origin[i] + ti[:, None] * direction[i]
        right = origin[j] + tj[:, None] * direction[j]
        p = (left + right) / 2
        keep = (s1 > 0.185) & (s1 < 0.7) & (s2 > 0.185) & (s2 < 0.7) & (np.abs(s1 - s2) < 0.20)
        keep &= (np.linalg.norm(left - right, axis=1) < 0.082) & (np.linalg.norm(p[:, :2], axis=1) < 2.85)
        keep &= (p[:, 2] < top) & (p[:, 2] > 0.35 * top)
        result.append(p[keep])
    return np.concatenate(result)


def find_housings(work, cams, fit, anchor, top, panels, cloud):
    rows = compact_rays(work, cams, fit, anchor, top)
    strict = min(10, max(5, round(0.08 * len(cams))))
    minimum = max(4, round(strict * 0.60))
    if len(rows) < minimum:
        return [], []
    tags = np.array([r[0] for r in rows])
    eyes = np.array([r[1] for r in rows])
    rays = np.array([r[2] for r in rows])
    size = np.array([r[3] for r in rows])
    circular = np.array([r[4] for r in rows])
    points = intersections(eyes, rays, size, top)
    if len(points) < minimum:
        return [], []
    dense_tree = cKDTree(cloud[cloud[:, 2] > 0.32 * top, :3])
    counts = cKDTree(points).query_ball_point(points, 0.115, return_length=True)
    found = []
    visited = []
    for ix in np.argsort(-counts):
        if counts[ix] < max(7, minimum) or len(visited) > 1800:
            break
        loc = points[ix]
        if visited and np.min(np.linalg.norm(np.asarray(visited) - loc, axis=1)) < 0.095:
            continue
        visited.append(loc)
        for turn in range(4):
            err = np.linalg.norm(np.cross(loc - eyes, rays), axis=1)
            span = size * np.linalg.norm(loc - eyes, axis=1)
            ok = (err < (0.12 if turn == 0 else 0.094)) & (span > 0.185) & (span < 0.73)
            idx = np.where(ok)[0]
            if len(idx) < minimum:
                break
            idx = idx[np.abs(span[idx] - np.median(span[idx])) < 0.155]
            if len(idx) < minimum:
                break
            unique = {}
            for k in idx[err[idx].argsort()]:
                unique.setdefault(tags[k], k)
            ids = np.array(list(unique.values()))
            if len(ids) < minimum:
                break
            weights = 1 / (0.035**2 + err[ids] ** 2)
            mats = (np.eye(3) - rays[ids, :, None] * rays[ids, None, :]) * weights[:, None, None]
            loc = np.linalg.lstsq(mats.sum(0), np.einsum("ijk,ik->j", mats, eyes[ids]), rcond=None)[0]
        else:
            if (rays[ids] @ rays[ids].T).min() > 0.92:
                continue
            residual = float(np.median(err[ids]))
            extent = float(np.median(span[ids]))
            if residual > 0.055 or not 0.26 < extent < 0.66:
                continue
            if not 0 < loc[2] < top:
                continue
            if len(dense_tree.query_ball_point(loc, 0.18)) < 10:
                continue
            # Foreground panels and connected heat sinks can produce partial box masks.
            near = [
                np.linalg.norm((loc - p["center"])[:2])
                for p in panels
                if abs(loc[2] - p["center"][2]) < p["height_m"] * 0.6 + 0.47
            ]
            if near and min(near) < 0.29:
                continue
            round_ids = np.flatnonzero(circular & (err < 0.16) & (span > 0.2) & (span < 0.72))
            is_disk = len(set(tags[round_ids])) >= 2
            if not is_disk:
                # A nearby radio housing is expected behind or beside a panel,
                # not out in its emitting half-space. No wiring is inferred.
                aligned = False
                for panel in panels:
                    diff = loc - panel["center"]
                    forward = compass(panel["azimuth_deg"])
                    cross = abs(diff[:2] @ [forward[1], -forward[0]])
                    if (
                        abs(diff[2]) < panel["height_m"] * 0.60 + 0.47
                        and 0.02 < -diff[:2] @ forward < 1.0
                        and cross < 0.50
                    ):
                        aligned = True
                        break
                if not aligned:
                    continue
            found.append(
                dict(
                    needs_review=len(ids) < strict or residual > 0.05,
                    center=loc.tolist(),
                    kind="dish" if is_disk else "box",
                    status="candidate",
                    reference="point",
                    evidence=sorted(set(tags[ids].tolist() + tags[round_ids].tolist())),
                    ray_residual_m=round(residual, 4),
                    apparent_span_m=round(extent, 3),
                )
            )
    kept = []
    for item in sorted(found, key=lambda d: (d["needs_review"], -len(d["evidence"]), d["ray_residual_m"])):
        if any(np.linalg.norm(np.subtract(item["center"], q["center"])) < 0.36 for q in kept):
            continue
        kept.append(item)
    accepted = []
    pending = []
    kept.sort(key=lambda d: -d["center"][2])
    for item in kept:
        if item.pop("needs_review"):
            item["id"] = f"REVIEW-{len(pending) + 1:02d}"
            pending.append(item)
        else:
            item["id"] = ("DISC-" if item["kind"] == "dish" else "BOX-") + f"{len(accepted) + 1:02d}"
            accepted.append(item)
    return accepted, pending
