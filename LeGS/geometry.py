import json
from pathlib import Path
from PIL import Image
import numpy as np


def gps(path):
    with Image.open(path) as im:
        g = im.getexif().get_ifd(34853)

    def angle(value, ref):
        a, b, c = map(float, value)
        return np.deg2rad((a + b / 60 + c / 3600) * (-1 if ref in ("S", b"S", "W", b"W") else 1))

    return [angle(g[2], g[1]), angle(g[4], g[3]), float(g[6]) * (-1 if g[5] in (1, b"\1") else 1)]


def enu(files):
    lat, lon, h = np.array([gps(p) for p in files]).T
    a = 6378137.0
    e2 = 1 - (1 - 1 / 298.257223563) ** 2
    d = 1 - e2 * np.sin(lat[0]) ** 2
    n = a / np.sqrt(d)
    m = a * (1 - e2) / d**1.5
    return np.stack([(lon - lon[0]) * n * np.cos(lat[0]), (lat - lat[0]) * m, h - h[0]], axis=1)


def align(C, G):
    X, Y = C - C.mean(0), G - G.mean(0)
    s = np.linalg.norm(Y) / np.linalg.norm(X)
    U, _, Vt = np.linalg.svd((s * X).T @ Y)
    if np.linalg.det(Vt.T @ U.T) < 0:
        Vt[-1] *= -1
    R = Vt.T @ U.T
    t = G.mean(0) - s * C.mean(0) @ R.T
    error = np.linalg.norm(s * C @ R.T + t - G, axis=1)
    return s, R, t, error


def json_write(path, d):
    def cast(a):
        if isinstance(a, np.ndarray):
            return a.tolist()
        if isinstance(a, np.generic):
            return a.item()
        raise TypeError(str(type(a)))

    Path(path).write_text(json.dumps(d, indent=2, ensure_ascii=False, default=cast, allow_nan=False))


def check_box(xyz, cameras, enu, xy_ratio=1.0, gamma=0.5):
    P, C, G = [np.asarray(v, dtype=np.float64) for v in (xyz, cameras, enu)]
    if C.shape != G.shape or len(C) < 4:
        raise ValueError("GPS 与相机中心需逐行匹配，至少 4 对")
    if len(P) > 500000:
        P = P[np.random.RandomState(0).choice(len(P), 500000, replace=False)]
    X, Y = C - C.mean(0), G - G.mean(0)
    if min(np.linalg.matrix_rank(X), np.linalg.matrix_rank(Y)) < 2:
        raise ValueError("机位退化")
    s = np.linalg.norm(Y) / np.linalg.norm(X)
    U, _, Vt = np.linalg.svd((X * s).T @ Y)
    if np.linalg.det(Vt.T @ U.T) < 0:
        Vt[-1] *= -1
    R = Vt.T @ U.T
    rms = np.sqrt(np.mean(np.sum((s * X @ R.T - Y) ** 2, axis=1)))
    up = R[2]
    h = np.cross(up, [0, 0, 1] if abs(up[2]) < 0.9 else [1, 0, 0])
    h /= np.linalg.norm(h)
    W = np.stack((h, np.cross(up, h), up))
    v, c = (P @ W.T) * s, (C @ W.T) * s
    center0 = c[:, :2].mean(0)
    dist = lambda a: np.linalg.norm(a[:, :2] - center0, axis=1)
    orbit = dist(c).mean()
    d, z = dist(v), v[:, 2]
    zn = z[d < max(0.5 * orbit, 2.0)]
    if len(zn) < 100 or np.ptp(zn) <= 0:
        raise ValueError("近中心点不足或高度范围退化，需按指南回退")
    hist, edges = np.histogram(zn, bins=np.arange(zn.min(), zn.max() + 0.5, 0.5))
    active = np.flatnonzero(hist > max(0.01 * hist.max(), 10))
    if not len(active):
        raise ValueError("没有有效直方图区间，需按指南回退")
    runs = np.split(active, np.where(np.diff(active) > 1)[0] + 1)
    run = max(runs, key=lambda a: (len(a), hist[a].sum()))
    lo, hi = edges[run[0]] - 2.0, edges[run[-1] + 1] + 2.0
    middle = np.abs(z - (lo + hi) / 2) <= (hi - lo) / 4
    xy = v[middle & (d < max(xy_ratio * orbit, 2.0)), :2]
    if len(xy) < 50:
        raise ValueError("中段点不足，需按指南回退")
    center = xy.mean(0)
    p = np.percentile(np.linalg.norm(xy - center, axis=1), 95)
    r = p - max(0.02 * p, 0.01)
    w = gamma * (orbit + r)
    if w < 0.1:
        raise ValueError("水平半宽退化，需按指南回退")
    ctr = W.T @ np.r_[center, (lo + hi) / 2] / s
    half = np.array([w, w, (hi - lo) / 2]) / s
    return dict(
        center_world=ctr,
        half_world=half,
        world_to_local=W,
        scale=s,
        gps_rms_m=rms,
        orbit_m=orbit,
        tower_radius_m=r,
    )


def capture_box(xyz, cam_xyz, gps_enu):
    import torch

    # Match check_box's deterministic sample without copying millions of points to the CPU.
    if len(xyz) > 500000:
        idx = np.random.RandomState(0).choice(len(xyz), 500000, replace=False)
        cloud = xyz.index_select(0, torch.as_tensor(idx, dtype=torch.long, device=xyz.device))
    else:
        cloud = xyz
    return check_box(cloud.detach().cpu().numpy(), cam_xyz, gps_enu, xy_ratio=0.5, gamma=0.5)
