"""Optional local stereo: rectify neighbouring oblique views and retain repeatable voxels."""

from __future__ import annotations

import math

import numpy as np
from scipy.spatial import cKDTree

from .geometry import unit


def poses(cameras, fit, anchor):
    result = {}
    for name, cam in cameras.items():
        r = np.asarray(cam["rotation"]) @ fit.rotation.T
        center = fit.apply(cam["center"]) - anchor
        result[name] = (center, r)
    return result


def choose_pairs(pos, budget=80):
    """Prefer similar pitch, overlapping views and a useful horizontal baseline."""
    pairs = {}
    for name, (c, r) in pos.items():
        options = []
        dist = np.linalg.norm(c[:2])
        if dist < 2:
            continue
        for other, (d, q) in pos.items():
            if name == other:
                continue
            delta = d - c
            b = np.linalg.norm(delta)
            if b < 0.4 or b < dist * 0.06 or b > dist * 0.42:
                continue
            if abs(delta[2]) > 0.25 * b or np.dot(r[2], q[2]) < 0.9:
                continue
            tangent = float(delta @ r[0]) / b
            if tangent < 0.7:
                continue
            score = abs(b / dist - 0.18) + abs(delta[2]) / b + 0.5 * (1 - tangent) + abs(r[2, 2] - q[2, 2])
            options.append((score, other))
        if options:
            score, next_id = min(options)
            pairs[name, next_id] = score
    order = sorted(pairs)
    if len(order) > budget:
        order = [order[i] for i in np.linspace(0, len(order) - 1, budget, dtype=int)]
    return order


def rectify(im, cam, rotation, virtual_k, w, h):
    import cv2 as cv

    f, cx, cy, k = cam["params"]
    intr = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]], float)
    mx, my = cv.initUndistortRectifyMap(
        intr, np.array([k, 0.0, 0.0, 0.0]), rotation, virtual_k, (w, h), cv.CV_32FC1
    )
    return cv.remap(im, mx, my, cv.INTER_LINEAR)


def clouds(work, cams, fit, anchor, height, budget=80, res=1280):
    """Return local metric points seen by independent stereo pairs, with view counts."""
    import cv2 as cv

    cv.setNumThreads(2)
    pos = poses(cams, fit, anchor)
    pairs = choose_pairs(pos, budget)
    voxels = []
    w = res
    h = 2 * int(0.4 * w)
    f = 0.72 * w
    K = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]], float)
    step = 0.055
    for it, (u, v) in enumerate(pairs):
        a, r = pos[u]
        b, q = pos[v]
        xx = unit(b - a)
        yy = unit(np.cross(r[2] + q[2], xx))
        zz = unit(np.cross(xx, yy))
        R = np.array([xx, yy, zz])
        focal_baseline = f * np.linalg.norm(b - a)
        z = np.linspace(-0.5, height + 1, 60)
        xyz = np.column_stack([z * 0, z * 0, z])
        d = (xyz - a) @ R.T
        keep = (d[:, 2] > 0) & (np.abs(d[:, 1]) < 0.7 * d[:, 2])
        if not keep.any():
            continue
        depth = d[keep, 2]
        far = depth.max() + 4
        near = max(3.0, depth.min() - 3)
        if keep[:8].any():
            far += 4
        lower = max(0, int(focal_baseline / far) - 2)
        upper = min(int(0.36 * w), int(focal_baseline / near) + 3)
        n = int(math.ceil((upper - lower) / 16)) * 16
        if n <= 0:
            continue

        def redressed(key, cam_r):
            raw = np.fromfile(work / "images" / (key + ".jpg"), np.uint8)
            im = cv.imdecode(raw, cv.IMREAD_GRAYSCALE)
            if im is None:
                raise ValueError("Unreadable image in local cache")
            return rectify(im, cams[key], R @ cam_r.T, K, w, h)

        left, right = redressed(u, r), redressed(v, q)
        matcher = cv.StereoSGBM_create(
            minDisparity=lower,
            numDisparities=n,
            blockSize=5,
            P1=200,
            P2=800,
            disp12MaxDiff=1,
            preFilterCap=31,
            uniquenessRatio=10,
            speckleWindowSize=40,
            speckleRange=2,
            mode=cv.STEREO_SGBM_MODE_SGBM_3WAY,
        )
        disparity = matcher.compute(left, right).astype(np.float32) / 16
        texture = cv.morphologyEx(left, cv.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
        y, x = np.nonzero((disparity > lower + 0.5) & (texture > 6) & (left > 5))
        if len(x) == 0:
            continue
        # Avoid overweighting large flat surfaces within a single image pair.
        x = x[::2]
        y = y[::2]
        dd = focal_baseline / disparity[y, x]
        cloud = np.column_stack([(x - w / 2) / f, (y - h / 2) / f, np.ones(len(x))]) * dd[:, None] @ R + a
        rad = np.linalg.norm(cloud[:, :2], axis=1)
        sel = (
            (cloud[:, 2] > -1.2)
            & (cloud[:, 2] < height + 1.0)
            & (rad < np.where(cloud[:, 2] < 3.6, 9, 4.2))
        )
        local = cloud[sel]
        voxel_id = np.round(local / step).astype(np.int32)
        codes = voxel_id @ np.array([1000000, 1000, 1], np.int64)
        _, keepidx = np.unique(codes, return_index=True)
        if len(keepidx):
            local = local[keepidx]
            voxels.append(np.column_stack([local, np.full(len(local), it)]).astype(np.float32))
        if (it + 1) % 12 == 0:
            print(f"Stereo {it + 1}/{len(pairs)} pairs", flush=True)
    if not voxels:
        return np.empty((0, 4))
    allpts = np.concatenate(voxels)
    coords = allpts[:, :3].astype(float)
    # Count distinct stereo baselines, not duplicate point samples in a single pair.
    tree = cKDTree(coords)
    chunks = []
    for index in range(0, len(coords), 40000):
        subset = coords[index : index + 40000]
        dist, ids = tree.query(subset, k=min(24, len(coords)), distance_upper_bound=0.092, workers=2)
        if ids.ndim != 2:
            continue
        ids = np.where(ids < len(coords), ids, len(coords))
        pairids = np.r_[allpts[:, 3], np.inf][ids]
        pairids.sort(axis=1)
        freq = 1 + np.sum((pairids[:, 1:] != pairids[:, :-1]) & np.isfinite(pairids[:, 1:]), axis=1)
        sel = freq >= 2
        chunks.append(np.column_stack([subset[sel], freq[sel]]))
    if not chunks:
        return np.empty((0, 4))
    return np.concatenate(chunks)
