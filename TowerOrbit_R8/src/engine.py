"""Geometry-only scoring. All rules compared on identical samples, pose errors and occluders."""
from core import *
from trajectory import *


@njit(parallel=True, cache=True)
def visibility(V, F, h, order, b, P, N, idx, C, M, M2, angles, K, dist, border, cosmin):
    hit = np.zeros((len(P), len(C)), np.uint8)
    for i in prange(len(P)):
        for k in range(len(C)):
            x = P[i, 0] - C[k, 0]
            y = P[i, 1] - C[k, 1]
            z = P[i, 2] - C[k, 2]
            co = abs(x * N[i, 0] + y * N[i, 1] + z * N[i, 2]) / math.sqrt(x * x + y * y + z * z)
            if co < cosmin:
                continue
            bit = 0
            if inframe(x, y, z, M[k], K, dist, border):
                bit += 1
            if angles[k] and inframe(x, y, z, M2[k], K, dist, border):
                bit += 2
            if bit != 0 and clear_segment(V, F, h, order, b, P[i], C[k], idx[i]):
                hit[i, k] = bit
    return hit


def view_index(routes):
    keys = {}
    blocks = []
    offset = 0
    poses = []
    for t in routes:
        idx = []
        for n,turn in zip(getattr(t,"counts",[t.n]*len(t.turns)),t.turns):
            item = (n, turn)
            if item not in keys:
                keys[item] = offset
                offset += n
                blocks.append(sweep(*item))
            idx.extend(range(keys[item], keys[item] + n))
        poses.append(idx)
    idx = np.full((len(poses), max(map(len, poses))), -1, dtype="i4")
    for i, x in enumerate(poses):
        idx[i, : len(x)] = x
    return np.vstack(blocks), idx


