"""CPU ray / projection primitives. Model and output paths are experiment-local."""
import os

for x in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[x] = "1"
os.environ["NUMBA_NUM_THREADS"] = os.getenv("ORBIT_WORKERS", "5")
from pathlib import Path
import numpy as np, json, csv, math, hashlib, time
from scipy.spatial import cKDTree
from numba import njit, prange

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("TOWERORBIT_SOURCE", str(ROOT.parent))).resolve()
OUT = ROOT / "results"
DESIGN = ROOT / "design"
CACHE = ROOT / "cache"
ZONES = ("ground", "cabinet", "shaft", "device", "support", "cable", "crown")
LABELS = ("站坪与基础", "机柜", "塔身与节点", "设备外壳", "支架与抱杆", "线缆", "塔顶附件")
# Calibrated native M3E model shared across all virtual scenes. No site inputs here.
K = np.array([[3713.29, 0.0, 2647.02], [0.0, 3713.29, 1969.28], [0.0, 0.0, 1.0]])
DIST = np.array([-0.11257524, 0.01487443, -0.00008572, 0.0000001, -0.02706411])


def save(path, obj):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".writing")
    tmp.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False, default=lambda v: v.tolist()),
        encoding="utf-8",
    )
    tmp.replace(path)


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def table(path, arr):
    arr = list(arr)
    keys = list(dict.fromkeys(k for row in arr for k in row))
    assert arr
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="raise")
        w.writeheader()
        w.writerows(arr)


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def build_bvh(V, F):
    cent = (V[F[:, 0]] + V[F[:, 1]] + V[F[:, 2]]) / 3
    tree = cKDTree(cent, leafsize=12, balanced_tree=True, compact_nodes=True)
    records = []

    def visit(n):
        i = len(records)
        records.append(None)
        if n.split_dim >= 0:
            visit(n.lesser)
            visit(n.greater)
            records[i] = (-1, -1, len(records))
        else:
            records[i] = (n.start_idx, n.end_idx, len(records))

    visit(tree.tree)
    return np.array(records, dtype="i4"), np.array(tree.indices, dtype="i4")


@njit(cache=True)
def boxes(V, F, h, order):
    b = np.empty((len(h), 6), dtype=np.float64)
    for i in range(len(h) - 1, -1, -1):
        beg, end, skip = h[i]
        for a in range(3):
            if beg < 0:
                l = i + 1
                r = h[l, 2]
                b[i, a] = min(b[l, a], b[r, a])
                b[i, a + 3] = max(b[l, a + 3], b[r, a + 3])
            else:
                lo = 1.0e10
                hi = -lo
                for j in range(beg, end):
                    f = order[j]
                    for k in range(3):
                        x = V[F[f, k], a]
                        lo = min(lo, x)
                        hi = max(hi, x)
                b[i, a] = lo - 1e-8
                b[i, a + 3] = hi + 1e-8
    return b


@njit(cache=True)
def clear_segment(V, F, h, order, b, p, cam, idx):
    x, y, z = p
    dx, dy, dz = cam[0] - x, cam[1] - y, cam[2] - z
    rx = 1 / dx if abs(dx) > 1.0e-14 else 1.0e15
    ry = 1 / dy if abs(dy) > 1.0e-14 else 1.0e15
    rz = 1 / dz if abs(dz) > 1.0e-14 else 1.0e15
    i = 0
    tol = 1e-5 / math.sqrt(dx * dx + dy * dy + dz * dz)
    while i < len(h):
        l = (b[i, 0] - x) * rx
        u = (b[i, 3] - x) * rx
        near = max(min(l, u), tol)
        far = min(max(l, u), 1.0)
        l = (b[i, 1] - y) * ry
        u = (b[i, 4] - y) * ry
        near = max(near, min(l, u))
        far = min(far, max(l, u))
        l = (b[i, 2] - z) * rz
        u = (b[i, 5] - z) * rz
        if max(near, min(l, u)) > min(far, max(l, u)):
            i = h[i, 2]
            continue
        if h[i, 0] >= 0:
            for j in range(h[i, 0], h[i, 1]):
                f = order[j]
                if f == idx:
                    continue
                a1, a2, a3 = F[f]
                ax, ay, az = V[a1]
                ex, ey, ez = V[a2, 0] - ax, V[a2, 1] - ay, V[a2, 2] - az
                wx, wy, wz = V[a3, 0] - ax, V[a3, 1] - ay, V[a3, 2] - az
                hx, hy, hz = dy * wz - dz * wy, dz * wx - dx * wz, dx * wy - dy * wx
                det = ex * hx + ey * hy + ez * hz
                if abs(det) < 1e-14:
                    continue
                inv = 1.0 / det
                sx, sy, sz = x - ax, y - ay, z - az
                u = (sx * hx + sy * hy + sz * hz) * inv
                if u < 0 or u > 1:
                    continue
                qx, qy, qz = sy * ez - sz * ey, sz * ex - sx * ez, sx * ey - sy * ex
                v = (dx * qx + dy * qy + dz * qz) * inv
                if v < 0 or u + v > 1:
                    continue
                t = (wx * qx + wy * qy + wz * qz) * inv
                if t > tol and t < 1.0:
                    return False
        i += 1
    return True


@njit(cache=True)
def inframe(px, py, pz, M, K, k, border):
    z = px * M[2, 0] + py * M[2, 1] + pz * M[2, 2]
    if z < 0.1:
        return False
    x = (px * M[0, 0] + py * M[0, 1] + pz * M[0, 2]) / z
    y = (px * M[1, 0] + py * M[1, 1] + pz * M[1, 2]) / z
    r = x * x + y * y
    if r > 1.10:
        return False
    m = 1.0 + r * (k[0] + r * (k[1] + k[4] * r))
    u = K[0, 0] * (x * m + 2 * k[2] * x * y + k[3] * (r + 2 * x * x)) + K[0, 2]
    v = K[1, 1] * (y * m + k[2] * (r + 2 * y * y) + 2 * k[3] * x * y) + K[1, 2]
    return border * 5280 <= u < (1 - border) * 5280 and border * 3956 <= v < (1 - border) * 3956


def tree_for(V, F):
    h, seq = build_bvh(V, F)
    return h, seq, boxes(V, F, h, seq)
