"""Image-to-mesh registration for a calibrated camera.

The texture coordinates must describe the same atlas as the reference image.
Do not apply the EXIF rotation unless you also transform the intrinsics.
"""
import numpy as np
from scipy.spatial import cKDTree
from scipy.optimize import least_squares
from .common import basis, orientation, unit, vector


def lift_uv(points, triangles, world):
    """Find the UV triangle containing each point and lift by barycentric interpolation.

    Returns retained source indices and their XYZ positions. Overlapping UV islands
    are ambiguous, so only use atlases whose islands have distinct support.
    """
    points = np.asarray(points, dtype=float).reshape(-1, 2)
    uv = np.asarray(triangles, dtype=float)
    xyz = np.asarray(world, dtype=float)
    if not len(uv) or uv.shape != (len(uv), 3, 2) or xyz.shape != (len(uv), 3, 3):
        raise ValueError("Expected matching UV and world triangles")
    tree = cKDTree(uv.mean(axis=1))

    def cross(x, y):
        return x[..., 0] * y[..., 1] - x[..., 1] * y[..., 0]

    hits = []
    positions = []
    for offset in range(0, len(points), 8192):
        p = points[offset : offset + 8192]
        k = min(22, len(uv))
        ix = tree.query(p, k=k)[1].reshape(len(p), k)
        t = uv[ix]
        x = t[:, :, 0]
        a = t[:, :, 1] - x
        b = t[:, :, 2] - x
        r = p[:, None] - x
        den = cross(a, b)
        den[np.abs(den) < 1e-12] = np.nan
        u = cross(r, b) / den
        v = cross(a, r) / den
        w = np.stack((1 - u - v, u, v), axis=2)
        score = np.nan_to_num(w.min(axis=2), nan=-np.inf)
        keep = np.flatnonzero(score.max(axis=1) >= -1e-8)
        best = score[keep].argmax(axis=1)
        hits.extend(keep + offset)
        positions.extend((xyz[ix[keep, best]] * w[keep, best, :, None]).sum(axis=1))
    return np.asarray(hits, dtype=int), np.asarray(positions, dtype=float).reshape(-1, 3)


def correspondences(texture, photo, uv_triangles, xyz_triangles, ratio=0.78):
    """RootSIFT texture-to-photo features. UV origin is bottom left, image origin top left."""
    import cv2 as cv

    def describe(image):
        kp, d = cv.SIFT_create(nfeatures=32000, contrastThreshold=0.023).detectAndCompute(
            image, None
        )
        if d is None or len(d) < 2:
            raise ValueError("Insufficient texture features")
        return np.asarray([k.pt for k in kp]), np.sqrt(d / (d.sum(1, keepdims=True) + 1e-8))

    h, w = texture.shape[:2]
    p, d = describe(texture)
    ids, xyz = lift_uv(p, np.asarray(uv_triangles) * [w, -h] + [-0.5, h - 0.5], xyz_triangles)
    if len(ids) < 2:
        raise ValueError("No usable texture-to-mesh correspondences")
    q, features = describe(photo)
    matcher = cv.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=66))
    accepted = [
        a for a, b in matcher.knnMatch(features, d[ids], k=2) if a.distance < ratio * b.distance
    ]
    return xyz[[m.trainIdx for m in accepted]], q[[m.queryIdx for m in accepted]]


def solve_pose(points, pixels, K, image_size, distortion=None):
    """Reject weak poses and keep only the inliers of an iteratively refined PnP fit."""
    import cv2 as cv

    x = np.ascontiguousarray(points, dtype=float)
    y = np.ascontiguousarray(pixels, dtype=float)
    K = vector(K, (3, 3))
    wh = vector(image_size, (2,))
    dist = None if distortion is None else np.asarray(distortion, dtype=float)
    if len(x) < 10 or x.shape != (len(x), 3) or y.shape != (len(x), 2) or np.any(wh <= 0):
        raise ValueError("Expected at least ten XYZ-to-pixel pairs with valid image dimensions")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Nonfinite tie point")
    ok, r, t, pts = cv.solvePnPRansac(
        x,
        y,
        K,
        dist,
        iterationsCount=6000,
        reprojectionError=10.0,
        confidence=0.9999,
        flags=cv.SOLVEPNP_AP3P,
    )
    if not ok or pts is None:
        raise ValueError("No consistent camera solution")
    ids = pts[:, 0]
    for limit in (9.0, 7.4, 6.6, 6.6):
        if len(ids) < 9:
            raise ValueError("Insufficient PnP inliers")
        r, t = cv.solvePnPRefineLM(x[ids], y[ids], K, dist, r, t)
        error = np.linalg.norm(cv.projectPoints(x, r, t, K, dist)[0][:, 0] - y, axis=1)
        M = cv.Rodrigues(r)[0]
        ids = np.flatnonzero((error < limit) & ((x @ M.T + t.ravel())[:, 2] > 0))
    if len(ids) < 9:
        raise ValueError("Insufficient positive-depth support")
    area = cv.contourArea(cv.convexHull(y[ids].astype(np.float32))) / wh.prod()
    if min(np.ptp(y[ids], axis=0) / wh) < 0.035 or area < 0.006 or np.median(error[ids]) > 5:
        raise ValueError("Insufficient spatial support for this pose")
    return dict(
        center=(-M.T @ t.ravel()).tolist(),
        world_to_camera=M.tolist(),
        support_fraction=float(area),
        inliers=ids.tolist(),
        median_p95_max_px=np.percentile(error[ids], [50, 95, 100]).tolist(),
    )


def project_box(points, pose, K, image_size, distortion=None):
    """Return a clipped native pixel box or None. Does not infer visibility through occlusion."""
    import cv2 as cv

    M = basis(pose["world_to_camera"])
    center = vector(pose["center"])
    xyz = np.ascontiguousarray(points, dtype=float).reshape(-1, 3)
    xyz = xyz[((xyz - center) @ M[2]) > 1e-7]
    if not len(xyz):
        return None
    d = None if distortion is None else np.asarray(distortion, dtype=float)
    pixels = cv.projectPoints(xyz, cv.Rodrigues(M)[0], -M @ center, vector(K, (3, 3)), d)[0][:, 0]
    low = np.maximum(np.floor(pixels.min(0)), 0)
    high = np.minimum(np.ceil(pixels.max(0)), np.asarray(image_size) - 1)
    if (low > high).any():
        return None
    return np.r_[low, high].astype(int).tolist()


def angle_windows(points_m, row, rotation):
    """Re-fit the housing front in overlapping windows. These are sensitivity checks."""
    R = basis(row["R"])
    w, t, h = row["size"]
    disk = row.get("shape") == "disk"
    if disk:
        t, h = h, w
    x, y, z = ((np.asarray(points_m) - row["center"]) @ R).T
    y -= t / 2
    m = (abs(y) < 0.025) & (abs(x) < 0.37 * w) & (abs(z) < 0.40 * h)
    windows = {
        "center": m,
        "narrow": m & (abs(x) <= 0.23 * w),
        "lower": m & (z < 0.15 * h),
        "upper": m & (z > -0.15 * h),
        "left": m & (x < 0.13 * w),
        "right": m & (x > -0.13 * w),
    }
    if disk:
        radius = np.hypot(x, z) / (w / 2)
        for low, high in [(0, 0.88), (0.8, 0.97), (0.88, 1.02), (0.96, 1.07)]:
            windows[f"ring_{low}_{high}"] = (radius > low) & (radius < high) & (abs(y) < 0.023)
    results = []
    for label, keep in windows.items():
        if keep.sum() < 8:
            continue
        A = np.c_[x[keep], z[keep], np.ones(keep.sum())]
        if np.linalg.matrix_rank(A) < 3:
            continue
        fit = least_squares(lambda d: A @ d - y[keep], np.zeros(3), loss="soft_l1", f_scale=0.003)
        a, b, _ = fit.x
        results.append(
            dict(
                window=label,
                count=int(keep.sum()),
                median_mm=float(np.median(abs(fit.fun)) * 1000),
                **orientation(unit(R @ [-a, 1, -b]), rotation),
            )
        )
    return results
