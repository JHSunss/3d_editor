"""Conservative front-face proposals for bright, vertically mounted panel radomes.

No trained weights or reference surveys. A contour needs support across distinct
calibrated images and a physically plausible triangulated quadrilateral.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

from .geometry import project, ray, unit
from .scene import angle, sector


def rectangles(image_path):
    import cv2 as cv

    rgb = cv.imdecode(np.fromfile(image_path, np.uint8), cv.IMREAD_COLOR)
    if rgb is None:
        return []
    h0, w0 = rgb.shape[:2]
    scale = min(1, 1400 / max(w0, h0))
    src = cv.resize(rgb, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA)
    h, w = src.shape[:2]
    gray = cv.cvtColor(src, cv.COLOR_BGR2GRAY)
    sat = cv.cvtColor(src, cv.COLOR_BGR2HSV)[:, :, 1]
    k = cv.getStructuringElement(cv.MORPH_ELLIPSE, (5, 5))
    texture = cv.morphologyEx(gray, cv.MORPH_GRADIENT, k)
    output = []
    for threshold, edgelimit in ((128, 27), (171, 42), (202, 58)):
        mask = ((gray > threshold) & (sat < 76) & (texture < edgelimit)).astype(np.uint8)
        mask = cv.morphologyEx(mask, cv.MORPH_OPEN, k)
        mask = cv.morphologyEx(mask, cv.MORPH_CLOSE, np.ones((5, 3), np.uint8))
        contours = cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[-2]
        for contour in contours:
            x, y, bw, bh = cv.boundingRect(contour)
            if bh < 0.065 * h or bw < max(10, 0.007 * w) or bw > bh * 0.92 or bh > h * 0.92:
                continue
            if min(x, y, w - x - bw, h - y - bh) < 2:
                continue
            area = cv.contourArea(contour)
            rect = cv.minAreaRect(contour)
            a, b = sorted(rect[1])
            if a < 0.011 * w or not 1.65 < b / a < 14:
                continue
            fill = area / (a * b)
            if fill < 0.65:
                continue
            box = cv.boxPoints(rect)
            outline = cv.convexHull(contour)
            for epsilon in (0.009, 0.016, 0.026, 0.04):
                alt = cv.approxPolyDP(outline, epsilon * cv.arcLength(outline, True), True)
                if len(alt) == 4 and cv.contourArea(alt) > 0.8 * area:
                    box = alt[:, 0].astype(float)
                    break
            # In image order: top left, top right, bottom right, bottom left.
            ind = np.argsort(box[:, 1])
            tops = box[ind[:2]]
            bottom = box[ind[2:]]
            quad = np.vstack([tops[np.argsort(tops[:, 0])], bottom[np.argsort(-bottom[:, 0])]])
            axis = quad[:2].mean(0) - quad[2:].mean(0)
            if abs(axis[0]) > abs(axis[1]) * 0.45:
                continue
            if min(np.linalg.norm(quad[0] - quad[1]), np.linalg.norm(quad[2] - quad[3])) < 0.50 * a:
                continue
            center = quad.mean(0)
            if any(np.linalg.norm(center - old[0]) < min(b, old[1]) * 0.16 for old in output):
                continue
            output.append((center, b, quad / scale, float(fill)))
    return [(q, prob) for _, _, q, prob in output]


def detections(work, cameras):
    import cv2 as cv

    cv.setNumThreads(1)
    from .scene import dump_json, load_json

    cache = work / "faces.json"
    if cache.is_file():
        return load_json(cache)
    result = {}
    for i, k in enumerate(cameras):
        result[k] = rectangles(work / "images" / (k + ".jpg"))
        if (i + 1) % 40 == 0:
            print(f"Examined {i + 1} registered views for panel faces", flush=True)
    dump_json(cache, result)
    return result


def face_hypotheses(work, cams, fit, anchor, height):
    """Find epipolar-compatible white quadrilaterals. Coordinates local to anchor."""
    rows = []
    for k, faces in detections(work, cams).items():
        if k not in cams:
            continue
        cam = cams[k]
        o = fit.apply(cam["center"]) - anchor
        for q, fill in faces:
            q = np.array(q)
            direction = fit.rotation @ ray(cam, q.mean(0))
            den = np.sum(direction[:2] ** 2)
            if den < 0.02:
                continue
            t = -o[:2] @ direction[:2] / den
            c = o + t * direction
            if t < 1 or np.linalg.norm(c[:2]) > 4 or c[2] < height * 0.25 or c[2] > height + 3:
                continue
            dirs = np.array([fit.rotation @ ray(cam, v) for v in q])
            rows.append((k, o, direction, dirs, fill))
    if len(rows) < 3:
        return []
    labels = np.array([r[0] for r in rows])
    eye = np.array([r[1] for r in rows])
    v = np.array([r[2] for r in rows])
    corners = np.array([r[3] for r in rows])
    first_idx, second_idx = np.triu_indices(len(rows), 1)
    delta = eye[second_idx] - eye[first_idx]
    dot = (v[first_idx] * v[second_idx]).sum(1)
    u = (delta * v[first_idx]).sum(1)
    w = (delta * v[second_idx]).sum(1)
    ti = (u - dot * w) / np.maximum(1 - dot * dot, 1e-10)
    tj = (dot * u - w) / np.maximum(1 - dot * dot, 1e-10)
    left = eye[first_idx] + ti[:, None] * v[first_idx]
    right = eye[second_idx] + tj[:, None] * v[second_idx]
    cn = (left + right) * 0.5
    sel = (labels[first_idx] != labels[second_idx]) & (ti > 1) & (tj > 1) & (dot < 0.982) & (dot > 0.18)
    sel &= (np.linalg.norm(left - right, axis=1) < 0.12) & (np.linalg.norm(cn[:, :2], axis=1) < 4)
    sel &= (cn[:, 2] > 0.35 * height) & (cn[:, 2] <= height + 0.3)
    seeds = cn[sel]
    if not len(seeds):
        return []
    # A single pair cannot establish a repeatable panel.
    tree = cKDTree(seeds)
    support = tree.query_ball_point(seeds, 0.17, return_length=True)
    solutions = []
    visited = []
    for i in np.argsort(-support):
        if support[i] < 2:
            break
        centre = seeds[i]
        if any(np.linalg.norm(centre - t) < 0.075 for t in visited):
            continue
        visited.append(centre)
        delta = centre - eye
        np.linalg.norm(delta, axis=1)
        dist = np.linalg.norm(np.cross(v, delta), axis=1)
        good = (dist < 0.14) & ((delta * v).sum(1) > 1)
        # Intersect each corner ray with a vertical through the estimated centre.
        sub = (corners[:, :, :2] * delta[:, None, :2]).sum(2) / np.maximum(
            (corners[:, :, :2] ** 2).sum(2), 1.0e-6
        )
        zz = eye[:, 2, None] + sub * corners[:, :, 2]
        sizes = zz[:, :2].mean(1) - zz[:, 2:].mean(1)
        good &= (sizes > 0.76) & (sizes < 3.85)
        if good.sum() < 3:
            continue
        median_h = np.median(sizes[good])
        good &= np.abs(sizes - median_h) < max(0.17, median_h * 0.15)
        unique = {}
        for ix in np.argsort(dist):
            if good[ix]:
                unique.setdefault(labels[ix], ix)
        ids = np.array(list(unique.values()), int)
        if len(ids) < 3:
            continue
        try:
            proposal = solve_face(eye[ids], corners[ids], labels[ids])
        except (ValueError, np.linalg.LinAlgError):
            continue
        if proposal and np.linalg.norm(proposal["center"] - centre) < 0.3:
            solutions.append(proposal)
    accepted = []
    # Require stronger multi-view support on larger surveys.
    minimum = max(3, min(7, math.ceil(len(cams) / 20)))
    for q in sorted(solutions, key=lambda a: (-len(a["evidence"]), a["fit_m"])):
        if len(q["evidence"]) < minimum:
            continue

        def overlaps(p):
            gap = np.abs(np.array(q["center"]) - p["center"])
            return np.linalg.norm(gap[:2]) < 0.32 and gap[2] < 0.43 * (q["height_m"] + p["height_m"])

        if any(overlaps(p) for p in accepted):
            continue
        accepted.append(q)
    refine_contours(work, accepted, cams, fit, anchor)
    accepted.sort(key=lambda a: (-round(a["center"][2], 1), a["azimuth_deg"]))
    for j, d in enumerate(accepted):
        d["id"] = f"AUTO-{j + 1:02d}"
    return accepted


def solve_face(eye, rays, labels):
    """Estimate corners in space, reject views with inconsistent masks, then orthogonalize."""

    def fit_corners(eyes, dirs):
        a = np.eye(3) - dirs[:, :, :, None] * dirs[:, :, None, :]
        return np.linalg.solve(a.sum(0), np.einsum("ikjl,il->kj", a, eyes)[..., None])[..., 0]

    for _ in range(4):
        points = fit_corners(eye, rays)
        residual = np.linalg.norm(np.cross(rays, points[None, :, :] - eye[:, None, :]), axis=-1)
        errors = np.median(residual, axis=1)
        if max(errors) < 0.105:
            break
        keep = errors < max(errors)
        if keep.sum() < 3:
            return None
        eye, rays, labels = eye[keep], rays[keep], labels[keep]
    if np.median(errors) > 0.078 or np.max(errors) > 0.14:
        return None
    centre = points.mean(0)
    hor = (points[1] + points[2] - points[0] - points[3]) / 2
    up = (points[0] + points[1] - points[2] - points[3]) / 2
    wid = np.linalg.norm(hor)
    hei = np.linalg.norm(up)
    if not (0.13 < wid < 0.92 and 0.8 < hei < 3.7 and 1.65 < hei / wid < 15):
        return None
    if up[2] / hei < 0.93 or abs(unit(hor) @ unit(up)) > 0.33:
        return None
    normal = unit(np.cross(hor, up))
    dirs = np.array([unit(v - centre) for v in eye])
    if np.min(dirs @ dirs.T) > 0.945:
        return None
    if normal @ dirs.mean(0) < 0:
        normal = -normal
    if np.median(dirs @ normal) < 0.42 or abs(normal[2]) > 0.4:
        return None
    az = angle(normal)
    tilt = -float(np.degrees(np.arcsin(normal[2])))
    return dict(
        center=centre.tolist(),
        kind="panel" if hei >= 1.85 else "short",
        width_m=float(wid),
        height_m=float(hei),
        depth_m=None,
        azimuth_deg=az,
        tilt_deg=tilt,
        electrical_deg=None,
        sector=sector(az),
        support=None,
        reference="front-face",
        status="candidate",
        fit_m=round(float(np.median(errors)), 4),
        evidence=sorted(labels.tolist()),
    )


def refine_contours(work, proposals, cams, fit, anchor):
    """Fit a near-vertical rounded profile to strong side gradients in multiple images."""
    if not proposals:
        return
    from functools import lru_cache

    import cv2 as cv

    from .scene import compass

    faces = detections(work, cams)

    @lru_cache(maxsize=5)
    def gradient(k):
        src = np.fromfile(work / "images" / (k + ".jpg"), np.uint8)
        return cv.Sobel(cv.imdecode(src, cv.IMREAD_GRAYSCALE), cv.CV_32F, 1, 0, ksize=3)

    for item in proposals:
        c = np.array(item["center"])
        a = np.radians(item["azimuth_deg"])
        t = np.tan(np.radians(item["tilt_deg"]))
        w = item["width_m"]
        origins = []
        directions = []
        sign = []
        for k in item["evidence"]:
            cam = cams[k]
            eye = fit.apply(cam["center"]) - anchor
            pp = project(cam, (c + anchor - fit.translation) @ fit.rotation / fit.scale)
            q = np.array(min(faces[k], key=lambda q: np.linalg.norm(np.mean(q[0], 0) - pp))[0])
            grad = gradient(k)
            for frac in np.linspace(0.13, 0.87, 9):
                left = q[0] + frac * (q[3] - q[0])
                right = q[1] + frac * (q[2] - q[1])
                for side, point in enumerate((left, right)):
                    idx = round(point[1])
                    r = round(np.clip((right[0] - left[0]) * 0.30, 8, 42))
                    col = round(point[0])
                    lo = max(col - r, 0)
                    hi = min(col + r + 1, grad.shape[1])
                    if not 4 < idx < grad.shape[0] - 5:
                        continue
                    cost = (1 - 2 * side) * grad[idx - 3 : idx + 4, lo:hi].mean(0)
                    if len(cost) < 3:
                        continue
                    cost *= np.exp(-0.65 * ((np.arange(lo, hi) - col) / r) ** 2)
                    if cost.max() < 37:
                        continue
                    x = lo + np.argmax(cost)
                    v = fit.rotation @ ray(cam, [x, idx])
                    origins.append(eye)
                    directions.append(v)
                    sign.append(1 - 2 * side)
        if len(origins) < 38:
            continue
        eyes = np.array(origins)
        dirs = np.array(directions)
        signs = np.array(sign)
        x0 = np.r_[c[:2], compass(item["azimuth_deg"]) * t, a, min(0.90, w * 1.1), 0.15, 0.035]

        def residual(x):
            cen = np.r_[x[:2], c[2]]
            axis = np.r_[x[2:4], 1]
            n = np.cross(dirs, axis)
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            f = np.array([np.sin(x[4]), np.cos(x[4]), 0])
            tangent = np.array([f[1], -f[0], 0])
            aa = abs(n @ tangent)
            bb = abs(n @ f)
            radius = min(x[7], x[6] / 2, x[5] / 2)
            support = aa * (x[5] / 2 - radius) + bb * (x[6] / 2 - radius) + radius
            dist = np.einsum("ij,ij->i", cen - eyes, n) * signs
            return dist - support

        bounds = (
            np.r_[c[:2] - 0.25, [-0.4, -0.4], a - 0.60, 0.11, 0.045, 0],
            np.r_[c[:2] + 0.25, [0.4, 0.4], a + 0.60, 0.94, 0.4, 0.09],
        )
        result = least_squares(
            residual, np.clip(x0, *bounds), bounds=bounds, loss="soft_l1", f_scale=0.012, max_nfev=60
        )
        x = result.x
        error = float(np.median(abs(result.fun)))
        if not result.success or error > 0.04 or abs(x[4] - a) > 0.48:
            continue
        item["edge_residual_m"] = round(error, 4)
        item["center"] = [float(x[0]), float(x[1]), float(c[2])]
        item["azimuth_deg"] = float(np.degrees(x[4]) % 360)
        item["tilt_deg"] = float(np.degrees(np.arctan(x[2:4] @ [np.sin(x[4]), np.cos(x[4])])))
        item["sector"] = sector(item["azimuth_deg"])
        item["width_m"] = float(x[5])
        item["depth_m"] = float(x[6]) if 0.055 < x[6] < 0.38 else None
        item["reference"] = "visible-profile"
    gradient.cache_clear()
