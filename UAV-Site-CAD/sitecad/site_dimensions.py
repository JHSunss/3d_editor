"""Plan measurements in local metres. Only the drawing and report round to mm."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .geometry import unit
from .photos import SurveyError
from .scene import hull


def tangent90(u):
    return np.array([-u[1], u[0]])


def mm(metres):
    return int(math.floor(float(metres) * 1000 + 0.5))


@dataclass
class Envelope:
    center: np.ndarray
    axis: np.ndarray
    length: float
    width: float

    @property
    def normal(self):
        return tangent90(self.axis)

    def corner(self, i, j):
        return self.center + i * self.length / 2 * self.axis + j * self.width / 2 * self.normal

    def corners(self):
        return np.array([self.corner(i, j) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]])


def extent(outline, axis=None):
    """Smallest oriented rectangle. For rails the longitudinal axis is explicit."""
    p = hull(np.asarray(outline, float))
    if len(p) < 3:
        raise SurveyError("A dimensioned outline requires at least three non-collinear points")
    edges = np.roll(p, -1, axis=0) - p

    def along(raw):
        u = unit(raw)
        v = tangent90(u)
        x, y = p @ u, p @ v
        a, b = np.ptp(x), np.ptp(y)
        c = (x.min() + x.max()) / 2 * u + (y.min() + y.max()) / 2 * v
        if axis is None and b > a:
            u, a, b = v, b, a
        if u[int(abs(u[1]) > abs(u[0]))] < 0:
            u = -u
        return Envelope(c, u, float(a), float(b))

    best = None
    for edge in [axis] if axis is not None else edges:
        box = along(edge)
        if best is None or box.length * box.width < best.length * best.width - 1e-10:
            best = box
    if min(best.width, best.length) < 0.001:
        raise SurveyError("Degenerate outline")
    return best


@dataclass
class Fence:
    code: str
    a: np.ndarray
    b: np.ndarray
    spans: list

    @property
    def axis(self):
        return unit(self.b - self.a)

    @property
    def normal(self):
        return tangent90(self.axis)

    @property
    def length(self):
        return float(np.linalg.norm(self.b - self.a))

    def point(self, t):
        return self.a + self.axis * t


def fence_lines(boundary, gates):
    """Merge straight pieces into consistently numbered sides. Exclude gate openings."""
    pts = [np.asarray(p, float) for p in boundary]
    if len(pts) < 3:
        return []
    while len(pts) > 3:
        for i, p in enumerate(pts):
            u = p - pts[i - 1]
            v = pts[(i + 1) % len(pts)] - p
            if (
                np.linalg.norm(u) < 1e-7
                or np.linalg.norm(v) < 1e-7
                or (u @ v > 0 and abs(tangent90(unit(u)) @ v) < 1e-5)
            ):
                pts.pop(i)
                break
        else:
            break
    if sum(tangent90(p) @ q for p, q in zip(pts, pts[1:] + pts[:1])) < 0:
        pts.reverse()
    # F1 faces most nearly south. Advance counter-clockwise around the boundary.
    start = max(
        range(len(pts)), key=lambda i: (round(unit(pts[(i + 1) % len(pts)] - pts[i])[0], 7), -pts[i][1])
    )
    pts = pts[start:] + pts[:start]
    fences = []
    for index, (a, b) in enumerate(zip(pts, pts[1:] + pts[:1]), 1):
        edge = Fence(f"F{index}", a, b, [])
        spans = [(0.0, edge.length)]
        for gate in gates:
            d = np.asarray(gate) - a
            if np.max(np.abs(d @ edge.normal)) > 0.05:
                continue
            lo, hi = sorted(d @ edge.axis)
            parts = []
            for left, right in spans:
                if lo > left:
                    parts.append((left, min(lo, right)))
                if hi < right:
                    parts.append((max(hi, left), right))
            spans = parts
        edge.spans = [(x, y) for x, y in spans if y - x > 1e-6]
        fences.append(edge)
    return fences


def perpendicular_gap(outline, edge):
    """Shortest perpendicular from actual projected profile to a finite fence span.

    A line extended past a corner or across a gate is not a physical fence.
    For parallel edges use the centre of the longest valid overlapping run.
    """
    poly = np.asarray(outline, float)
    x = (poly - edge.a) @ edge.axis
    y = (poly - edge.a) @ edge.normal
    candidates = []
    for j in range(len(poly)):
        i = j - 1
        dx = x[j] - x[i]
        dy = y[j] - y[i]
        for lo, hi in edge.spans:
            if abs(dx) < 1e-9:
                if not lo - 1e-8 <= x[i] <= hi + 1e-8:
                    continue
                a, b = 0.0, 1.0
            else:
                clip_start, clip_end = sorted(((lo - x[i]) / dx, (hi - x[i]) / dx))
                a, b = max(clip_start, 0.0), min(clip_end, 1.0)
                if b < a - 1e-8:
                    continue
            ya, yb = y[i] + a * dy, y[i] + b * dy
            if max(ya, yb) < -1e-7:
                continue
            if abs(dy) < 1e-7:
                t = (a + b) / 2
            elif ya * yb <= 0:
                t = -y[i] / dy
            else:
                t = a if ya < yb else b
            gap = max(0.0, float(y[i] + t * dy))
            foot = edge.point(x[i] + t * dx)
            candidates.append((gap, abs((b - a) * dx), foot))
    if not candidates:
        return None
    dist, _, pt = min(candidates, key=lambda a: (round(a[0], 6), -a[1]))
    return dist, pt, pt + dist * edge.normal


def describe_pad(asset, tag, fences):
    profile = np.asarray(asset["outline"], float)
    box = extent(profile)
    distances = []
    for edge in fences:
        gap = perpendicular_gap(profile, edge)
        if gap is not None:
            distances.append((edge, *gap))
    distances.sort(key=lambda a: a[1])
    # Choose two directions (not two parallel walls) to locate the pad in plan.
    refs = []
    for item in distances:
        if not refs or abs(item[0].axis @ refs[0][0].axis) < 0.5:
            refs.append(item)
        if len(refs) == 2:
            break
    return {
        "tag": tag,
        "id": asset["id"],
        "box": box,
        "distances": distances,
        "refs": refs,
        "profile": profile,
    }


def measured_rails(key, rails, skins):
    """Use the two long channel solids. Crossbars and posts are not part of the span."""
    rows = np.asarray(rails, float)
    if rows.shape != (2, 2, 2):
        raise SurveyError("Two plan-view rail axes are required")
    axis = unit(rows[0, 1] - rows[0, 0])
    if abs(unit(rows[1, 1] - rows[1, 0]) @ axis) < 0.9999:
        raise SurveyError(f"{key}: uneven cable tray rails")
    gap = abs((rows[1].mean(0) - rows[0].mean(0)) @ tangent90(axis))
    outer = extent(np.concatenate(skins), axis)
    if gap < 1.0e-5 or gap > outer.width:
        raise SurveyError(f"{key}: inconsistent cable tray rail spacing")
    return dict(
        id=key,
        outline=outer.corners().tolist(),
        axis=outer.axis.tolist(),
        rail_axes=rows.tolist(),
        source="rail-solids",
    )


def tray_metrics(item):
    box = extent(item["outline"], item.get("axis"))
    gap = None
    if "rail_axes" in item:
        rails = np.asarray(item["rail_axes"])
        gap = float(abs((rails[1].mean(0) - rails[0].mean(0)) @ box.normal))
        if gap <= 0 or gap > box.width + 1.0e-5:
            raise SurveyError("Tray axis spacing exceeds outside width")
    return {"id": item["id"], "box": box, "gap": gap, "source": item.get("source", "outline")}


def plan_measurements(site):
    fences = fence_lines(site["boundary"], site.get("gates", []))
    slabs = []
    bases = []
    for o in site["footprints"]:
        if o["kind"] == "slab":
            slabs.append(describe_pad(o, "B" + str(len(slabs) + 1), fences))
        if o["kind"] == "base":
            bases.append(describe_pad(o, "P" + str(len(bases) + 1), fences))
    trays = []
    for j, item in enumerate(site.get("trays", []), 1):
        trays.append(dict(tray_metrics(item), tag=f"Z{j}"))
    if not trays:
        trays = legacy_trays(site.get("routes", []))
    return dict(fences=fences, slabs=slabs, bases=bases, trays=trays)


def report(metrics):
    def outline(d):
        b = d["box"]
        return dict(
            mark=d["tag"],
            id=d["id"],
            length_mm=mm(b.length),
            width_mm=None if d.get("source") == "rail-axes-only" else mm(b.width),
        )

    def pad(d):
        return dict(
            outline(d),
            offsets_mm={edge.code: mm(distance) for edge, distance, *_ in d["distances"]},
            locate_by=[edge.code for edge, *_ in d["refs"]],
        )

    return dict(
        length_unit="mm",
        fence_reference="boundary centreline, excluding gate openings",
        tray_reference="horizontal outside envelope of side channels; no posts or drop cables",
        fence_sides=[dict(id=f.code, start_m=f.a.tolist(), end_m=f.b.tolist()) for f in metrics["fences"]],
        slabs=[pad(d) for d in metrics["slabs"]],
        foundations=[pad(d) for d in metrics["bases"]],
        trays=[
            dict(outline(d), rail_spacing_mm=None if d["gap"] is None else mm(d["gap"]), source=d["source"])
            for d in metrics["trays"]
        ],
        tray_plan_sum_mm=mm(sum(d["box"].length for d in metrics["trays"])) if metrics["trays"] else None,
    )


def legacy_trays(routes):
    """Recognize rail axes and repeated rungs from the old flattened linework.

    No rail section is available, so these runs have no outside width.
    """
    lines = np.asarray(
        [ln for ln in routes if len(ln) == 2 and np.linalg.norm(np.subtract(*ln)) > 0.01], float
    )
    if len(lines) < 5:
        return []
    vec = lines[:, 1] - lines[:, 0]
    spans = np.linalg.norm(vec, axis=1)
    dirs = vec / spans[:, None]
    used = set()
    output = []
    for i, (ends, axis) in enumerate(zip(lines, dirs)):
        if i in used:
            continue
        origin = ends[0]
        normal = tangent90(axis)
        other = np.flatnonzero(
            (np.arange(len(lines)) > i) & (np.abs(spans - spans[i]) < 0.003) & (abs(dirs @ axis) > 0.99999)
        )
        for j in other:
            if j in used:
                continue
            offset = (lines[j] - origin) @ normal
            gap = float(np.mean(offset))
            if not 0.02 < abs(gap) < 0.85 * spans[i] or max(abs(offset - gap)) > 0.004:
                continue
            if abs(min((lines[j] - origin) @ axis)) > 0.01:
                continue
            across = np.sort((lines - origin) @ normal, axis=1)
            stations = (lines.mean(1) - origin) @ axis
            mask = (abs(dirs @ axis) < 0.03) & (np.max(abs(across - sorted([0, gap])), axis=1) < 0.01)
            rungs = stations[mask & (stations >= -0.01) & (stations <= spans[i] + 0.01)]
            if len(np.unique(rungs.round(3))) < 3 or np.ptp(rungs) < 0.45 * spans[i]:
                continue
            used.update((i, j))
            output.append(
                dict(
                    tag=f"Z{len(output) + 1}",
                    id=f"RAILS-{len(output) + 1}",
                    source="rail-axes-only",
                    gap=abs(gap),
                    box=extent(lines[[i, j]].reshape(-1, 2), axis),
                )
            )
            break
    return output
