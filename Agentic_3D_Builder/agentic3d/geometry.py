"""Closed polygon solids for Blender generated from common metric profiles."""
import math
import numpy as np
from .common import basis, unit, positive, vector
from functools import lru_cache


def V(x):
    return np.asarray(x, dtype=float)


def un(x):
    return unit(x)


@lru_cache(None)
def circle(k):
    a = np.arange(k) * (2 * math.pi / k)
    return np.c_[np.cos(a), np.sin(a)]


@lru_cache(None)
def facets(k, N=2, hollow=False):
    def sheet(i, j, rev=False):
        return [
            tuple([i + a, i + (a + 1) % k, j + (a + 1) % k, j + a][:: (-1 if rev else 1)])
            for a in range(k)
        ]

    if hollow:
        return sheet(0, k) + sheet(2 * k, 3 * k, True) + sheet(0, 2 * k, True) + sheet(k, 3 * k)
    return sum([sheet(i * k, (i + 1) * k) for i in range(N - 1)], []) + [
        tuple(range(k - 1, -1, -1)),
        tuple(range((N - 1) * k, N * k)),
    ]


def validate_piece(t):
    tag = t["tag"]
    if tag not in {"rect", "round", "pipe", "sweep", "rounded", "L", "C", "gusset", "polygon"}:
        raise ValueError(f"Unsupported solid type {tag}")
    if tag in {"round", "pipe", "sweep"}:
        positive(t["r"], "radius")
        if type(t["k"]) is not int or not 3 <= t["k"] <= 4096:
            raise ValueError("Invalid circle segmentation")
    if tag == "pipe":
        positive(t["g"], "wall thickness")
        if t["g"] >= t["r"]:
            raise ValueError("Hollow tube requires wall thickness < radius")
    if tag == "sweep":
        p = V(t["xyz"])
        if p.ndim != 2 or p.shape[1] != 3 or len(p) < 2 or not np.isfinite(p).all():
            raise ValueError("A sweep requires at least two finite 3D points")
        d = np.diff(p, axis=0)
        length = np.linalg.norm(d, axis=1)
        if np.min(length) < 1e-8:
            raise ValueError("Repeated point in sweep")
        u = d / length[:, None]
        if np.any(np.sum(u[1:] * u[:-1], axis=1) < -0.999999):
            raise ValueError("Reversal in sweep")
        return
    vector(t["c"])
    basis(t["B"])
    positive(t["h"], "extrusion length")
    if tag == "rect":
        positive(t["w"], "width")
        positive(t["t"], "depth")
    elif tag not in {"round", "pipe"}:
        p = V(t["poly"])
        if p.ndim != 2 or p.shape[1] != 2 or len(p) < 3 or not np.isfinite(p).all():
            raise ValueError("Invalid profile")
        u = np.roll(p, -1, axis=0)
        if (
            np.min(np.linalg.norm(p - u, axis=1)) < 1e-10
            or abs(np.sum(p[:, 0] * u[:, 1] - p[:, 1] * u[:, 0])) < 1e-14
        ):
            raise ValueError("Degenerate profile")


def make_one(t):
    validate_piece(t)
    tag = t["tag"]
    if tag == "sweep":
        pts = V(t["xyz"])
        k = t["k"]
        p = circle(k) * t["r"]
        d = np.diff(pts, axis=0)
        d = d / np.linalg.norm(d, axis=1)[:, None]
        z = np.vstack([d[0], d[:-1] + d[1:], d[-1]])
        z /= np.linalg.norm(z, axis=1)[:, None]
        xx = [un(np.cross(z[0], [1.0, 0.0, 0.0] if abs(z[0, 0]) < 0.8 else [0.0, 1.0, 0.0]))]
        for axis in z[1:]:
            q = xx[-1] - axis * (axis @ xx[-1])
            if np.linalg.norm(q) < 1e-8:
                q = np.cross(axis, [0, 0, 1])
            xx.append(un(q))
        x = V(xx)
        y = np.cross(z, x)
        v = (
            pts[:, None, :] + p[None, :, 0:1] * x[:, None, :] + p[None, :, 1:2] * y[:, None, :]
        ).reshape(-1, 3)
        return v, facets(k, len(pts)), k * (len(pts) - 1)
    h = t["h"] * 0.5
    if "poly" in t:
        p = V(t["poly"])
        q = np.roll(p, -1, axis=0)
        if np.sum(p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]) < 0:
            p = p[::-1]
    elif "w" in t:
        p = V([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * [t["w"] * 0.5, t["t"] * 0.5]
    else:
        p = circle(t["k"]) * t["r"]
    k = len(p)
    v = np.zeros((k * 2, 3))
    v[:k, :2] = p
    v[k:, :2] = p
    v[:k, 2] = -h
    v[k:, 2] = h
    hollow = tag == "pipe"
    if hollow:
        b = v.copy()
        b[:, :2] *= (t["r"] - t["g"]) / t["r"]
        v = np.concatenate([v, b])
    smooth = 0
    if tag in ["round", "pipe"] and k > 9:
        smooth = k * (2 if hollow else 1)
    return v @ V(t["B"]).T + t["c"], facets(k, 2, hollow), smooth


def shape(o):
    v = []
    f = []
    smooth = []
    materials = []
    lens = []
    seg = []
    for t in o["solids"]:
        b, s, g = make_one(t)
        if not np.isfinite(b).all():
            raise ValueError(o["id"])
        l = len(v)
        f.extend([tuple(j + l for j in face) for face in s])
        v.extend(b.tolist())
        materials.extend([t["m"]] * len(s))
        smooth.extend([True] * g + [False] * (len(s) - g))
        lens.append(len(b))
        seg.append(len(s))
    return V(v), f, smooth, materials, lens, seg


def rgb(s):
    return np.array([int(s[i : i + 2], 16) for i in [0, 2, 4]]) / 255.0


def linear(s):
    v = rgb(s)
    return np.where(v < 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
