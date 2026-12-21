"""Fixed-width PLY / NPZ ingestion, connected planar patches and housing depth evidence."""
import math
from pathlib import Path

import numpy as np


def read_mesh(path):
    try:
        v, f = _load(Path(path))
    except (IndexError, KeyError, OverflowError, TypeError) as exc:
        raise ValueError("Unsupported or truncated mesh data") from exc
    if v.ndim != 2 or v.shape[1] != 3 or not len(v) or not np.isfinite(v).all():
        raise ValueError("Expected finite 3D vertices")
    if (
        f.ndim != 2
        or f.shape[1] != 3
        or not len(f)
        or f.dtype.kind not in "iu"
        or f.min() < 0
        or f.max() >= len(v)
    ):
        raise ValueError("Expected valid integer triangle indices")
    return v, f.astype(np.int64)


def _load(f):
    if f.suffix.lower() == ".npz":
        with np.load(f, allow_pickle=False) as a:
            return a["vertices"].astype(float), a["faces"]
    if f.suffix.lower() != ".ply":
        raise ValueError("Use triangulated NPZ for other formats")
    types = dict(
        char="i1",
        uchar="u1",
        int="i4",
        uint="u4",
        float="f4",
        double="f8",
        short="i2",
        ushort="u2",
        float32="f4",
        uint8="u1",
        int32="i4",
        uint32="u4",
    )
    with f.open("rb") as s:
        elems = {}
        fmt = None
        if s.readline().strip() != b"ply":
            raise ValueError("Missing PLY signature")
        for _ in range(4096):
            raw = s.readline(65536)
            if not raw:
                raise ValueError("Truncated PLY header")
            line = raw.decode("ascii", "replace").strip().split()
            if not line:
                continue
            if line[0] == "end_header":
                break
            if line[0] == "format":
                fmt = line[1]
            if line[0] == "element":
                name = line[1]
                elems[name] = (int(line[2]), [])
            if line[0] == "property":
                elems[name][1].append(line[1:])
        else:
            raise ValueError("Oversized PLY header")
        if fmt != "binary_little_endian" or list(elems)[:2] != ["vertex", "face"]:
            raise ValueError("Expected binary little-endian PLY with vertices then faces")
        n, props = elems["vertex"]
        if n < 3 or n > f.stat().st_size // 3:
            raise ValueError("Invalid vertex count")
        v = np.fromfile(s, [(k, "<" + types[t]) for t, k in props], n)
        if len(v) != n:
            raise ValueError("Truncated vertices")
        xyz = np.column_stack([v[k] for k in "xyz"]).astype(float)
        n, props = elems["face"]
        dtype = []
        counts = {}
        idx = None
        if n < 1 or n > f.stat().st_size // 3:
            raise ValueError("Invalid face count")
        for a in props:
            if a[0] == "list":
                count = int(np.fromfile(s, "<" + types[a[1]], 1)[0])
                s.seek(-np.dtype(types[a[1]]).itemsize, 1)
                if count < 1 or count > 64:
                    raise ValueError("Unsupported list size")
                if a[-1] in ("vertex_indices", "vertex_index"):
                    idx = a[-1]
                dtype.extend([("_" + a[-1], "<" + types[a[1]]), (a[-1], "<" + types[a[2]], count)])
                counts["_" + a[-1]] = count
                s.seek(
                    sum(np.dtype(t[1]).itemsize * (t[2] if len(t) == 3 else 1) for t in dtype[-2:]),
                    1,
                )
            else:
                dtype.append((a[1], "<" + types[a[0]]))
                s.seek(np.dtype(types[a[0]]).itemsize, 1)
        if not idx or np.dtype(dtype).itemsize * n > f.stat().st_size:
            raise ValueError("Invalid face layout")
        s.seek(-np.dtype(dtype).itemsize, 1)
        t = np.fromfile(s, dtype, n)
        if len(t) != n or any(np.any(t[k] != v) for k, v in counts.items()) or t[idx].shape[1] != 3:
            raise ValueError("Expected uniformly packed triangle faces")
        return xyz, t[idx]


def patches(v, f, tolerance=14, min_faces=5):
    tri = v[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(n, axis=1) / 2
    n /= np.maximum(area * 2, 1e-15)[:, None]
    edges = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    code = edges[:, 0] * len(v) + edges[:, 1]
    order = code.argsort()
    adj = np.flatnonzero(np.diff(code[order]) == 0)
    a = order[adj] % len(f)
    b = order[adj + 1] % len(f)
    ok = np.einsum("ij,ij->i", n[a], n[b]) > math.cos(math.radians(tolerance))
    parent = np.arange(len(f))
    for x, y in zip(a[ok], b[ok]):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        while parent[y] != y:
            parent[y] = parent[parent[y]]
            y = parent[y]
        if x != y:
            parent[max(x, y)] = min(x, y)
    while np.any(parent[parent] != parent):
        parent = parent[parent]
    ix = parent.argsort()
    splits = np.r_[0, np.flatnonzero(np.diff(parent[ix])) + 1, len(ix)]
    candidates = []
    for l, r in zip(splits[:-1], splits[1:]):
        if r - l < min_faces:
            continue
        sub = ix[l:r]
        a = area[sub]
        nm = (n[sub] * a[:, None]).sum(0)
        length = np.linalg.norm(nm)
        if length < 0.82 * a.sum() or length < 1e-12:
            continue
        nm /= length
        point = tri[sub].reshape(-1, 3)
        cen = point.mean(0)
        T = np.cross([0, 0, 1], nm)
        if np.linalg.norm(T) < 0.001:
            T = np.cross([0.0, 1, 0], nm)
        T /= np.linalg.norm(T)
        U = np.cross(nm, T)
        M = np.stack([T, U, nm])
        q = (point - cen) @ M.T
        low, high = q.min(0), q.max(0)
        d = high - low
        if min(d[:2]) <= 0:
            continue
        ratio = a.sum() / np.prod(d[:2])
        center = cen + (low + high) * 0.5 @ M
        score = float(a.sum() * min(ratio, 1) ** 2 / (1 + 5 * d[2] / min(d[:2])))
        candidates.append(
            dict(
                center=center.tolist(),
                normal=nm.tolist(),
                span=d.tolist(),
                area=float(a.sum()),
                fill=float(ratio),
                score=score,
                seed_face=int(sub[a.argmax()]),
                faces=int(r - l),
            )
        )
    candidates.sort(key=lambda r: -r["score"])
    for i, a in enumerate(candidates):
        a["key"] = f"F{i+1:05}"
    return candidates


def runs(v, step):
    if not np.isfinite(step) or step <= 0:
        raise ValueError("Vertical cell step must be positive")
    # count occupied vertical slices per cell over four shifted lattices
    out = []
    for dx, dy in [(0, 0), (0.5, 0.5), (0.5, 0), (0, 0.5)]:
        b = np.floor(v / step + [dx, dy, 0]).astype(int)
        occ = np.unique(b, axis=0)
        br = np.where((np.diff(occ[:, :2], axis=0) != 0).any(1) | (np.diff(occ[:, 2]) > 2))[0] + 1
        ends = np.r_[0, br, len(occ)]
        for j in np.nonzero(np.diff(ends) >= 8)[0]:
            i, k = ends[j], ends[j + 1] - 1
            out.append(
                [
                    *list((occ[i, :2] + [0.5 - dx, 0.5 - dy]) * step),
                    occ[i, 2] * step,
                    (occ[k, 2] + 1) * step,
                    int(k - i + 1),
                ]
            )
    kept = []
    for row in sorted(out, key=lambda t: -t[4]):
        x, y, l, h, n = row
        if any(
            (a - x) ** 2 + (b - y) ** 2 < step**2 and min(h, d) - max(l, c) > 0.65 * (h - l)
            for a, b, c, d, _ in kept
        ):
            continue
        kept.append(row)
        if len(kept) >= 1500:
            break
    return kept


def refine(v, f, patch, sign):
    c = np.array(patch["center"])
    n = np.array(patch["normal"]) * sign
    w, h, _ = patch["span"]
    t = np.cross([0, 0, 1], n)
    if np.linalg.norm(t) < 1e-6:
        raise ValueError("Select a non-horizontal outward face")
    t /= np.linalg.norm(t)
    up = np.cross(n, t)
    rot = np.array([t, up, n])
    a = (v - c) @ rot.T
    # preselect faces by their first vertex; the patch estimate defines the search scale
    filt = (np.abs(a[f[:, 0]]) < [w * 0.9, h * 0.78, w]).all(1)
    tri = a[f[filt]]
    normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    areas = np.linalg.norm(normals, axis=1)
    normals /= np.maximum(areas, 1e-18)[:, None]
    if not len(tri) or not areas.sum():
        raise ValueError("Empty surface region")
    rng = np.random.default_rng(23)
    ids = rng.choice(len(tri), 32000, p=areas / areas.sum())
    pts = np.einsum("ij,ijk->ik", rng.dirichlet([1, 1, 1], len(ids)), tri[ids])
    x, y, z = pts.T
    M = np.c_[x, y, np.ones(len(x))]
    co = np.zeros(3)
    for k in [0.22, 0.12, 0.07, 0.05]:
        mask = (
            (abs(x) < w * 0.43)
            & (abs(y) < h * 0.44)
            & (abs(z - M @ co) < w * k)
            & (normals[ids, 2] > 0.8)
        )
        if mask.sum() < 50:
            raise ValueError("Front plane unresolved. Check winding and seed.")
        co = np.linalg.lstsq(M[mask], z[mask], rcond=None)[0]
    residual = z - M @ co
    front = (
        (abs(residual) < w * 0.055)
        & (abs(x) < w * 0.62)
        & (abs(y) < h * 0.6)
        & (normals[ids, 2] > 0.58)
    )
    if not front.any():
        raise ValueError("No usable face boundary")
    bounds = np.percentile(pts[front, :2], [0.3, 99.7], axis=0)
    back = (
        (abs(x) < w * 0.39)
        & (abs(y) < h * 0.38)
        & (residual < -w * 0.05)
        & (residual > -w * 0.95)
        & (normals[ids, 2] < -0.74)
    )
    gaps = -residual[back]
    depth = None
    support = None
    if len(gaps) > 50:
        hist, edges = np.histogram(gaps, bins=36, range=(0, w))
        near = gaps[abs(gaps - edges[hist.argmax()] - w / 72) < w * 0.07]
        support = len(near) / len(gaps)
        if support > 0.35:
            depth = float(np.median(near))
    n2 = np.array([-co[0], -co[1], 1]) @ rot
    n2 /= np.linalg.norm(n2)
    mid = bounds.mean(0)
    face = c + np.array([*mid, np.dot([*mid, 1], co)]) @ rot
    return dict(
        front=face.tolist(),
        n=n2.tolist(),
        width=float(np.diff(bounds, axis=0)[0, 0]),
        length=float(np.diff(bounds, axis=0)[0, 1]),
        depth=depth,
        back_support=support,
        median_residual=float(np.median(abs(residual[mask]))),
    )
