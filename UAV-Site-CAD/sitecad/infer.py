"""Geometric hypotheses for single-tower orbits. Everything inferred is provisional."""

from __future__ import annotations

import math
from itertools import combinations

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d, maximum_filter

from .photos import SurveyError


def peak(values, bin_width, quantile=0.1):
    if len(values) < 8:
        raise SurveyError("Not enough surface samples")
    lo, hi = np.quantile(values, [quantile, 1 - quantile])
    bins = np.arange(lo, hi + 2 * bin_width, bin_width)
    count, edges = np.histogram(values, bins=bins)
    k = np.argmax(gaussian_filter1d(count.astype(float), 0.7))
    return edges[k] + bin_width / 2


def find_station(cams, fit, points):
    """Estimate the tower axis from the intersection of camera headings and elevation support."""
    centers = fit.apply(np.array([c["center"] for c in cams.values()]))
    dirs = np.array([c["rotation"][2] for c in cams.values()]) @ fit.rotation.T
    valid = np.linalg.norm(dirs[:, :2], axis=1) > 0.14
    if valid.sum() < 3:
        raise SurveyError("No horizontal convergence. Mark the site axis in the photo review.")
    dirs = dirs[valid, :2]
    centers = centers[valid]
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    normal = np.eye(2) - dirs[:, :, None] * dirs[:, None, :]
    use = np.ones(len(dirs), bool)
    for _ in range(3):
        a = normal[use].sum(0)
        if np.linalg.cond(a) > 70:
            raise SurveyError("No stable tower axis in camera headings. Mark ground and apex.")
        origin = np.linalg.solve(a, np.einsum("ijk,ik->j", normal[use], centers[use, :2]))
        err = np.linalg.norm(np.einsum("ijk,ik->ij", normal, centers[:, :2] - origin), axis=1)
        use = err <= max(0.5, 2.75 * np.median(err))
    radius = np.linalg.norm(points[:, :2] - origin, axis=1)
    core = points[radius < 4.0]
    if len(core) < 50:
        raise SurveyError("Tower not located. Mark ground and apex to constrain the search.")
    low = core[core[:, 2] < np.quantile(core[:, 2], 0.57) + 0.3, 2]
    ground = peak(low, 0.1, 0.015)
    high = np.quantile(core[:, 2], 0.995)
    if high - ground < 4:
        raise SurveyError("Could not separate grade and tower. Mark ground and apex to proceed.")
    upper = core[core[:, 2] > (ground * 0.35 + high * 0.65)]
    if len(upper) < 12:
        raise SurveyError("Too few elevated observations to infer a station.")
    xy = origin * 0.32 + np.median(upper[:, :2], axis=0) * 0.68
    return np.r_[xy, ground], float(high - ground)


def local_peaks(points, step=0.075):
    bins = np.arange(-4, 4 + step, step)
    hist = np.histogram2d(*points[:, :2].T, bins=[bins, bins])[0]
    h = gaussian_filter(hist, 1)
    peaks = np.argwhere((maximum_filter(h, 5) == h) & (h > max(0.6, 0.10 * h.max())))
    peaks = sorted(peaks, key=lambda v: -h[tuple(v)])[:12]
    return np.array([bins[v] + step / 2 for v in peaks]).reshape((-1, 2))


def fit_legs(cloud, height):
    """Trace nearly straight, tapered supports. Require a recurring 3- or 4-leg polygon."""
    p = cloud[
        (cloud[:, 2] > height * 0.07)
        & (cloud[:, 2] < height * 0.68)
        & (np.linalg.norm(cloud[:, :2], axis=1) < 4),
        :3,
    ]
    if len(p) < 500:
        return []
    zs = np.linspace(height * 0.105, height * 0.645, 26)
    peaks = [local_peaks(p[abs(p[:, 2] - z) < max(0.32, height * 0.013)]) for z in zs]
    if sum(len(row) >= 3 for row in peaks) < 13:
        return []
    candidates = []
    for i in (0, 2, 4):
        for j in (20, 23, 25):
            for a in peaks[i]:
                for b in peaks[j]:
                    vec = (b - a) / (zs[j] - zs[i])
                    if np.linalg.norm(vec) > 0.12:
                        continue
                    guess = a + (zs[:, None] - zs[i]) * vec
                    for _ in range(2):
                        hits = np.array(
                            [
                                row[np.argmin(np.linalg.norm(row - q, axis=1))] if len(row) else [9.0, 9.0]
                                for row, q in zip(peaks, guess)
                            ]
                        )
                        dist = np.linalg.norm(hits - guess, axis=1)
                        good = dist < 0.14
                        if good.sum() < 13:
                            break
                        model = np.polyfit(zs[good], hits[good], 1)
                        guess = model[1] + zs[:, None] * model[0]
                    if good.sum() >= 16:
                        score = np.maximum(0, 1 - (dist / 0.15) ** 2).mean()
                        candidates.append((float(score), model))
    unique = []
    for s, path in sorted(candidates, key=lambda a: -a[0]):
        if any(np.linalg.norm(p[1] - path[1]) < 0.25 for _, p in unique):
            continue
        unique.append((s, path))
        if len(unique) == 12:
            break
    best = 0.46
    result = []
    for n in (3, 4):
        for group in combinations(unique, n):
            lines = np.array([v for _, v in group])
            bases = lines[:, 1]
            mid = bases + lines[:, 0] * height * 0.60
            top = bases + lines[:, 0] * height
            if np.linalg.norm(bases.mean(0)) > 1.45:
                continue
            idx = np.argsort(np.arctan2(*(bases - bases.mean(0)).T[::-1]))
            penalty = 0
            for corners in (bases[idx], mid[idx], top[idx]):
                sides = np.linalg.norm(corners - np.roll(corners, 1, axis=0), axis=1)
                radii = np.linalg.norm(corners - corners.mean(0), axis=1)
                if min(sides) < 0.45 or np.std(sides) / sides.mean() > 0.14:
                    penalty = 1
                    break
                penalty += np.std(sides) / sides.mean() + np.std(radii) / radii.mean()
            if penalty > 0.52:
                continue
            score = np.mean([s for s, _ in group]) - 0.58 * penalty
            if score > best:
                best = score
                result = lines[idx]
    if len(result) == 0:
        return []
    # Refit to raw observations in a narrow tube and weight elevation bands equally.
    fitted = []
    for direction, origin in result:
        nearby = p[np.linalg.norm(p[:, :2] - origin - p[:, 2:] * direction, axis=1) < 0.13]
        for _ in range(2):
            centers = []
            for z in zs:
                q = nearby[abs(nearby[:, 2] - z) < 0.34]
                if len(q) > 8:
                    centers.append(np.median(q, axis=0))
            if len(centers) < 10:
                return []
            vals = np.array(centers)
            direction, origin = np.polyfit(vals[:, 2], vals[:, :2], 1)
            nearby = nearby[
                np.linalg.norm(nearby[:, :2] - origin - nearby[:, 2:] * direction, axis=1) < 0.095
            ]
        fitted.append((direction, origin))
    return np.array(fitted).tolist()


def top_levels(p, initial):
    """Separate the dense crown from an isolated slender extension, if present."""
    sub = p[np.linalg.norm(p[:, :2], axis=1) < 3.7]
    if len(sub) < 30:
        return initial, None
    z = sub[:, 2]
    if len(sub) < 1500:
        return float(np.percentile(z, 99)), None
    edges = np.arange(0, max(z) + 0.3, 0.2)
    h = np.histogram(z, bins=edges)[0]
    active = np.flatnonzero(h > max(20, np.percentile(h[h > 0], 90) * 0.075))
    if len(active) < 5:
        return initial, None
    main = float(edges[active[-1] + 1])
    isolated = sub[z > main + 0.25]
    if len(isolated) < 70 or np.ptp(isolated[:, 2]) < 0.6:
        return main, None
    center = np.median(isolated[:, :2], axis=0)
    rod = isolated[np.linalg.norm(isolated[:, :2] - center, axis=1) < 0.13]
    if len(rod) < len(isolated) * 0.65:
        return main, None
    high = float(np.percentile(rod[:, 2], 98))
    if high <= main + 0.4:
        return main, None
    return main, [np.r_[center, main].tolist(), np.r_[center, high].tolist()]


def decimate(p, cell, limit):
    if not len(p):
        return []
    codes = np.round(p / cell).astype(np.int32)
    _, idx = np.unique(codes, axis=0, return_index=True)
    if len(idx) > limit:
        idx = idx[np.linspace(0, len(idx) - 1, limit, dtype=int)]
    return np.round(p[idx], 4).tolist()


def fence_candidate(cloud):
    """Propose a rectangular enclosure only when four long edges are supported."""
    zone = cloud[(cloud[:, 2] > 1.45) & (cloud[:, 2] < 2.38), :2]
    radius = np.linalg.norm(zone, axis=1)
    zone = zone[(radius > 2.6) & (radius < 8.75)]
    if len(zone) < 350:
        return []
    idx = np.unique(np.rint(zone / 0.05).astype(int) @ [10000, 1], return_index=True)[1]
    xy = zone[idx]

    def score(degree):
        a = np.radians(degree)
        axes = np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
        uv = xy @ axes.T
        positions = []
        pts = []
        for x in uv.T:
            for sign in (-1, 1):
                dist = x * sign
                chosen = dist[(dist > 2.65) & (dist < 7.7)]
                hist = np.bincount((chosen * 20).astype(int), minlength=156)
                density = gaussian_filter1d(hist.astype(float), 2)
                i = density.argmax()
                positions.append(sign * (i * 0.05 + 0.025))
                pts.append(density[i])
        return np.log1p(pts).sum(), axes, positions

    _, axes, bounds = max((score(a) for a in range(90)), key=lambda q: q[0])
    uv = xy @ axes.T
    for j, edge in enumerate(bounds):
        d = j // 2
        other = 1 - d
        tail = uv[abs(uv[:, d] - edge) < 0.15, other]
        lo, hi = bounds[other * 2 : other * 2 + 2]
        hist = np.histogram(tail, bins=np.linspace(lo, hi, 25))[0]
        baseline = np.mean(np.abs(uv[:, d] - edge) < 0.15)
        flank = np.mean((np.abs(uv[:, d] - edge) > 0.30) & (np.abs(uv[:, d] - edge) < 0.70))
        if (hist >= 2).mean() < 0.64 or baseline < 0.012 or baseline < 0.48 * flank:
            return []
    x1, x2, y1, y2 = bounds
    return (np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]]) @ axes).tolist()


def observed_braces(points, legs, height):
    """Vote for straight diagonals independently on each measured tower face."""
    if len(legs) < 3 or not len(points):
        return []
    p = points[(points[:, 2] > 1) & (points[:, 2] < 0.86 * height), :3]
    if not len(p):
        return []
    order = sorted(legs, key=lambda leg: math.atan2(leg["points"][0][1], leg["points"][0][0]))

    def xy(leg, z):
        path = np.asarray(leg["points"])
        return np.column_stack([np.interp(z, path[:, 2], path[:, i]) for i in [0, 1]])

    result = []
    for first, second in zip(order, order[1:] + order[:1]):
        a = xy(first, p[:, 2])
        v = xy(second, p[:, 2]) - a
        u = ((p[:, :2] - a) * v).sum(1) / np.maximum((v * v).sum(1), 0.0001)
        gap = np.linalg.norm(p[:, :2] - a - v * u[:, None], axis=1)
        ok = (gap < 0.085) & (u > 0.09) & (u < 0.91)
        t, z = u[ok], p[ok, 2]
        if len(z) < 60:
            continue
        # Use one vote per spatial cell so dense patches cannot create spurious braces.
        grid = np.array([t / 0.018, z / 0.04]).T.round().astype(int)
        ix = np.unique(grid[:, 0] * 100000 + grid[:, 1], return_index=True)[1]
        t, z = t[ix], z[ix]
        options = []
        for slope in np.r_[np.arange(-4.4, -0.85, 0.065), np.arange(0.85, 4.4, 0.065)]:
            offsets = z - slope * (t - 0.5)
            counts = np.bincount(np.maximum(0, (offsets / 0.06).astype(int)), minlength=2)
            score = gaussian_filter1d(counts.astype(float), 1)
            for idx in np.flatnonzero((score == maximum_filter(score, 9)) & (score >= 5)):
                value = (idx + 0.5) * 0.06
                mask = abs(offsets - value) < 0.103
                coverage = (np.histogram(t[mask], bins=np.linspace(0.09, 0.91, 14))[0] >= 1).mean()
                if coverage < 0.76 or mask.sum() < 18:
                    continue
                if value - abs(slope) / 2 < 0.3 or value + abs(slope) / 2 > height:
                    continue
                options.append((coverage * score[idx], value, slope))
        picked = []
        for _, level, slope in sorted(options, reverse=True):
            if any(abs(level - h) < max(0.55, 0.72 * abs(m)) and slope * m > 0 for h, m in picked):
                continue
            z1 = level - slope / 2
            z2 = level + slope / 2
            delta = np.linalg.norm(xy(second, [z2])[0] - xy(first, [z1])[0])
            if not 0.58 < abs(slope) / max(delta, 0.05) < 1.55:
                continue
            result.append([np.r_[xy(first, [z1])[0], z1].tolist(), np.r_[xy(second, [z2])[0], z2].tolist()])
            picked.append((level, slope))
    return result


def ground_candidates(cloud, boundary, feet):
    """Detect compact, persistent above-grade objects inside an enclosure.

    Estimated envelopes are intentionally labelled as unclassified. A rooftop,
    power cabinet, transformer and other equipment can have similar silhouettes.
    """
    from scipy.ndimage import find_objects, label

    if len(boundary) != 4:
        return []
    b = np.array(boundary)
    origin = b.mean(0)
    edge = b[1] - b[0]
    edge = edge / max(1e-7, np.linalg.norm(edge))
    axes = np.array([edge, [-edge[1], edge[0]]])
    limit = np.max(abs((b - origin) @ axes.T), axis=0)
    if np.min(limit) < 1 or np.max(limit) > 10:
        return []
    ab = (cloud[:, :2] - origin) @ axes.T
    sel = (np.abs(ab) < limit - 0.14).all(1) & (cloud[:, 2] > 1.15) & (cloud[:, 2] < 2.32)
    if sel.sum() < 1000:
        return []
    step = 0.05
    cuts = np.arange(-10, 10.01, step)
    grid = np.histogram2d(*ab[sel].T, bins=cuts)[0]
    smooth = gaussian_filter(grid, 1)
    threshold = max(3.5, np.percentile(smooth[smooth > 1], 92) * 0.35)
    labels, _ = label(smooth >= threshold)
    footprint = None
    if len(feet) >= 3 and np.linalg.matrix_rank(np.asarray(feet) - np.mean(feet, axis=0)) == 2:
        from scipy.spatial import ConvexHull

        footprint = ConvexHull(feet).equations
    candidates = []
    for j, sl in enumerate(find_objects(labels), start=1):
        indices = np.argwhere(labels[sl] == j)
        if not 16 <= len(indices) <= 800:
            continue
        indices += np.array([w.start for w in sl])
        vals = smooth[tuple(indices.T)]
        if vals.max() < max(11, threshold * 1.9):
            continue
        points = (indices + 0.5) * step - 10
        center = points.mean(0)
        world = center @ axes + origin
        if min(limit - abs(center)) < 0.31 or np.linalg.norm(world) < 1.15:
            continue
        if any(np.linalg.norm(world - f) < 0.5 for f in feet):
            continue
        if footprint is not None and np.max(footprint[:, :2] @ world + footprint[:, 2]) < 0.23:
            continue
        dims = np.ptp(points, axis=0) + step
        if dims.min() < 0.2 or dims.max() > 1.65 or dims.max() > dims.min() * 3.0:
            continue
        if len(indices) * step**2 < 0.37 * dims.prod():
            continue
        half = dims / 2
        box = center + np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * half
        inside = (np.abs(ab[sel] - center) < half).all(1)
        elevations = cloud[sel, 2][inside]
        if len(elevations) < 45:
            continue
        candidates.append(
            dict(
                center=world.tolist(),
                outline=(box @ axes + origin).tolist(),
                height_m=float(np.median(elevations)),
                kind="unknown",
                status="candidate",
            )
        )
    candidates.sort(key=lambda o: (-o["center"][1], o["center"][0]))
    for i, ob in enumerate(candidates):
        ob["id"] = f"YARD-{i + 1:02d}"
    return candidates


def support_proposals(cloud, devices):
    """Look for a repeatable upright behind each panel. Never infer a cable pairing."""
    posts = []
    if not devices:
        return posts
    for item in devices:
        if item.get("kind") not in ("panel", "short") or item.get("azimuth_deg") is None:
            continue
        if not item.get("height_m") or item.get("status") != "candidate":
            continue
        point = np.asarray(item["center"])
        a = np.radians(item["azimuth_deg"])
        longitudinal = -np.array([np.sin(a), np.cos(a)])
        lateral = np.array([np.cos(a), -np.sin(a)])
        span = item["height_m"]
        delta = cloud[np.abs(cloud[:, 2] - point[2]) < 0.68 * span, :3] - point
        if not len(delta):
            continue
        depth = delta[:, :2] @ longitudinal
        width = delta[:, :2] @ lateral
        first = max(0.125, (item.get("depth_m") or 0) * 0.5 + 0.05)
        mask = (depth > first) & (depth < 0.70) & (abs(width) < 0.19)
        if mask.sum() < 90:
            continue
        coords = np.column_stack([depth[mask], width[mask], delta[mask, 2]])
        counts, bins = np.histogramdd(
            coords,
            bins=[
                np.arange(first, 0.74, 0.025),
                np.arange(-0.2, 0.215, 0.025),
                np.linspace(-0.65 * span, 0.65 * span, 23),
            ],
        )
        density = gaussian_filter(counts, (1.25, 1.25, 0.4))
        score = np.minimum(density, 1.15).mean(axis=2)
        i, j = np.unravel_index(score.argmax(), score.shape)
        if score[i, j] < 0.68 or score[i, j] < np.median(score) * 1.42:
            continue
        z = density[i, j]
        coverage = np.flatnonzero(z > 0.5)
        if len(coverage) < 14 or np.max(np.diff(coverage)) > 5:
            continue
        xy = point[:2] + longitudinal * (bins[0][i] + 0.0125) + lateral * (bins[1][j] + 0.0125)
        endpts = [[*xy, float(point[2] + bins[2][ix])] for ix in [coverage[0], coverage[-1] + 1]]
        # Ambiguous or merged structures stay unassigned.
        if any(
            np.linalg.norm(xy - np.array(s["points"][0][:2])) < 0.15
            and abs(point[2] - np.mean(s["points"], axis=0)[2]) < span
            for s in posts
        ):
            continue
        key = f"POST-{len(posts) + 1:02d}"
        posts.append(dict(id=key, status="candidate", points=endpts, occupied_slices=len(coverage)))
        item["support"] = key
        item["support_status"] = "candidate"
    return posts
