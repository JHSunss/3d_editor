"""Place plan measurements on SC-01. Dimensions refer to full-size model geometry."""

from __future__ import annotations

from itertools import product

import numpy as np

from .cad import F, P, length, unit, width
from .site_dimensions import mm, tangent90


def _segments(el):
    ty = el.dxftype()
    if ty in ("INSERT", "DIMENSION"):
        for obj in el.virtual_entities():
            yield from _segments(obj)
    elif ty == "LINE":
        yield el.dxf.start, el.dxf.end
    elif ty == "LWPOLYLINE":
        pts = el.get_points("xy")
        if el.closed:
            pts = pts + [pts[0]]
        yield from zip(pts, pts[1:])
    elif ty == "CIRCLE":
        c = np.array(el.dxf.center)[:2]
        v = np.eye(2) * el.dxf.radius
        for x in v:
            yield c - x, c + x


class Clearance:
    """Score possible dimension locations against existing ink, in paper mm."""

    def __init__(self, s):
        self.s = s
        self.used = 0
        self.ink = np.empty((0, 2, 2))
        self.words = np.empty((0, 2))
        self.cabinets = []
        self.update()

    def update(self):
        lines = []
        chars = []
        items = list(self.s.m)
        for ent in items[self.used :]:
            if ent.dxf.layer == "SAMPLE":
                continue
            if ent.dxftype() == "INSERT" and ent.dxf.layer in ("EQUIP", "CANDIDATE"):
                for pl in ent.virtual_entities():
                    if pl.dxftype() == "LWPOLYLINE":
                        self.cabinets.append(np.array([self.s.paper(v) for v in pl.get_points("xy")]))
            lines.extend((self.s.paper(a), self.s.paper(b)) for a, b in _segments(ent))
            text = (
                [ent]
                if ent.dxftype() == "TEXT"
                else (
                    [a for a in ent.virtual_entities() if a.dxftype() == "MTEXT"]
                    if ent.dxftype() == "DIMENSION"
                    else []
                )
            )
            for t in text:
                if t.dxftype() == "TEXT":
                    align, pt, _ = t.get_placement()
                    ang = t.dxf.rotation
                    ht = t.dxf.height / self.s.sc / 0.765
                    size = width(t.dxf.text, ht, t.dxf.style == "CNB")
                    off = -size * (
                        0.5 if align.name.endswith("CENTER") else 1 if align.name.endswith("RIGHT") else 0
                    )
                else:
                    pt = t.dxf.insert
                    ang = t.get_rotation()
                    ht = t.dxf.char_height / self.s.sc / 0.765
                    size = width(t.plain_text(), ht)
                    off = -size / 2
                r = np.deg2rad(ang)
                v = P(np.cos(r), np.sin(r))
                c = self.s.paper(pt)
                for h in (-0.46 * ht, 0.0, 0.46 * ht):
                    chars.extend(
                        c + v * dx + tangent90(v) * h
                        for dx in np.linspace(off, off + size, max(3, int(size) + 1))
                    )
        if lines:
            self.ink = np.concatenate((self.ink, np.asarray(lines)))
        if chars:
            self.words = np.vstack([self.words, chars])
        self.used = len(items)

    def hits(self, c, u, w, h):
        basis = np.stack((u, tangent90(u)), axis=1)
        p = (self.ink - c) @ basis
        half = P(w, h) * 0.5
        delta = p[:, 1] - p[:, 0]
        delta[np.abs(delta) < 1e-10] = 1e-10
        start = (-half - p[:, 0]) / delta
        end = (half - p[:, 0]) / delta
        lo = np.maximum(0, np.min([start, end], axis=0).max(axis=1))
        hi = np.minimum(1, np.max([start, end], axis=0).min(axis=1))
        words = np.count_nonzero(np.all(abs((self.words - c) @ basis) <= half, axis=1))
        return int(np.sum(hi > lo)), words

    def score(self, a, b, u, base, prefix="", height=2.67):
        u = F(u)
        if u[0] < -1e-7 or (abs(u[0]) < 1e-7 and u[1] < 0):
            u = -u
        p, q = [base + u * ((v - base) @ u) for v in (a, b)]
        size = width(prefix + str(mm(length(p - q) * self.s.sc / 1000)), height / 0.765)
        label = (p + q) * 0.5 + tangent90(u) * (height * 0.5 + 0.68)
        overlap, other = self.hits(label, u, size + 2.4, height / 0.765 + 1.5)
        cost = 100 * overlap + 200 * other
        for poly in self.cabinets:
            edges = np.roll(poly, -1, axis=0) - poly
            normals = np.column_stack((-edges[:, 1], edges[:, 0]))
            test = np.sum(normals * (label - poly), axis=1)
            if np.all(test >= 0) or np.all(test <= 0):
                cost += 1000
            for i, j in [(a, p), (b, q), (p, q)]:
                if np.linalg.norm(i - j) < 0.1:
                    continue
                seg = np.array([i, j])
                basis = np.asarray([unit(j - i), tangent90(unit(j - i))])
                along = (poly - seg.mean(0)) @ basis.T
                if along[:, 1].min() < 0 < along[:, 1].max() and min(abs(along[:, 0])) < length(j - i) / 2:
                    cost += 25
        if not (19 < label[0] < 372 and 46 < label[1] < 380):
            cost += 5000
        for i, j in [(a, p), (b, q), (p, q)]:
            if length(j - i) < 0.1:
                continue
            lines, chars = self.hits((i + j) * 0.5, unit(j - i), max(0.4, length(j - i) - 0.65), 0.75)
            cost += 1.2 * lines + 40 * chars
        return cost + 0.12 * (length(a - p) + length(b - q))

    def tag(self, c, shape, mark, avoid):
        def options():
            span = np.ptp(shape, axis=0)
            if min(span) > 11:
                yield c
            for extra in (0, 3.2, 6.4):
                for dx, dy in (
                    (1, 0),
                    (-1, 0),
                    (0, -1),
                    (0, 1),
                    (1, -0.7),
                    (1, 0.7),
                    (-1, -0.7),
                    (-1, 0.7),
                ):
                    yield c + P(dx * (span[0] / 2 + 5.9 + extra), dy * (span[1] / 2 + 4.7 + extra))

        def penalty(p):
            n, t = self.hits(p, P(1, 0), width(mark, 3.53, True) + 1.8, 5.3)
            return n * 65 + t * 70 + sum(120 for q in avoid if length(p - q) < 10) + length(p - c)

        return min(options(), key=penalty)

    def place(self, options):
        candidates = list(options)
        if not candidates:
            return
        best = min(candidates, key=lambda option: sum(self.score(*e[:4], e[5], e[6]) for e in option))
        for e in best:
            self.s.projected_dim(*e)
        self.update()


def _pad_axis(d):
    """Use an outer chain only for a truly parallel fence."""
    box = d["box"]
    for edge, gap, *_ in d["refs"]:
        if abs(edge.axis @ box.axis) > 1 - 1e-8 and gap > 0:
            return edge
    return None


def _pad_chain(s, pr, fence, d):
    rect = d["box"]
    u = fence.axis
    n = fence.normal
    near = rect.center - n * rect.width / 2
    a, b = near - rect.length / 2 * u, near + rect.length / 2 * u
    start = pr(fence.a)
    finish = pr(fence.b)
    pa = pr(a)
    pb = pr(b)
    line = start - 10 * n
    s.projected_dim(pa, pb, u, line, "DIM-SLAB")
    for p, q, normal in ((start, pa, u), (pb, finish, -u)):
        span = float((q - p) @ u)
        # A corner can land in a gate opening or beyond an adjoining finite run.
        adjacent = any(
            f.normal @ normal > 1 - 1.0e-7 and abs(distance * 1000 / s.sc - span) < 0.001
            for f, distance, *_ in d["distances"]
        )
        if span > 8 and adjacent:
            s.projected_dim(p, q, u, line, "DIM-FENCE")


def _end_options(pr, edge, rect):
    """Measure the short edge and the adjacent wall offset on a common witness line."""
    n = edge.normal
    u = edge.axis
    for sign, offset in product((1, -1), (7.0, 10.0, 14.0, 18.0)):
        c = rect.center + u * sign * rect.length / 2
        inside = c + n * rect.width / 2
        outside = c - n * rect.width / 2
        foot = outside - edge.normal * ((outside - edge.a) @ n)
        t = (foot - edge.a) @ u
        if not any(lo - 1e-6 <= t <= hi + 1e-6 for lo, hi in edge.spans):
            continue
        a, b, f = pr(outside), pr(inside), pr(foot)
        line = a + sign * offset * u
        dims = [(a, b, n, line, "DIM-SLAB", "", 2.65)]
        if (a - f) @ n > 0.5:
            dims.append((f, a, n, line, "DIM-FENCE", "", 2.42))
        yield dims


def _edge_options(rect, pr, along, layer, prefix=""):
    direction = rect.axis if along else rect.normal
    for sign, offset in product(
        (1, -1), ((5.5, 8.0, 11.0, 15.0, 19.0) if along else (3.8, 4.4, 5.5, 8.0, 11.0, 15.0, 19.0))
    ):
        if along:
            a, b = pr(rect.corner(-1, sign)), pr(rect.corner(1, sign))
            normal = rect.normal
        else:
            a, b = pr(rect.corner(sign, -1)), pr(rect.corner(sign, 1))
            normal = rect.axis
        yield [(a, b, direction, a + sign * offset * normal, layer, prefix, 2.60 if along else 2.42)]


def _slab_mark(pr, clear, d):
    rect = d["box"]
    options = []
    for i, j in product(
        (0, -0.18, 0.18, -0.33, 0.33, -0.48, 0.48, -0.6, 0.6, -0.73, 0.73), (0, 0.39, -0.39)
    ):
        pos = pr(rect.corner(i, j))
        hits, words = clear.hits(pos, P(1, 0), 13.5, 7)
        options.append((hits * 10 + words * 30 + i * i + j * j, pos))
    pos = min(options, key=lambda x: x[0])[1]
    clear.s.text(*pos, d["tag"], 4.17, "SLAB", "c", True)
    clear.update()


def draw_measurements(s, pr, metrics):
    slabs = metrics["slabs"]
    trays = metrics["trays"]
    outer = {}
    for d in slabs:
        edge = _pad_axis(d)
        # A chain to a fence corner gives a true perpendicular offset only on a
        # rectangular run. Else use the two actual measured points directly.
        if edge and edge.spans != [(0.0, edge.length)]:
            continue
        if edge:
            sides = metrics["fences"]
            k = next(i for i, f in enumerate(sides) if f is edge)
            if any(abs(f.axis @ edge.axis) > 1.0e-6 for f in (sides[k - 1], sides[(k + 1) % len(sides)])):
                continue
        if edge and all(
            -1e-5 <= (p - edge.a) @ edge.axis <= edge.length + 1e-5 for p in d["box"].corners()
        ):
            outer.setdefault(edge.code, d)
    for edge in metrics["fences"]:
        a, b = pr(edge.a), pr(edge.b)
        u, n = edge.axis, edge.normal
        gate_cuts = sorted(
            set([0.0, edge.length] + [max(0.0, min(edge.length, g)) for q in edge.spans for g in q])
        )
        split = len(gate_cuts) > 2
        outer_dist = 22 if edge.code in outer or split else 13
        if split and edge.code not in outer:
            for x0, x1 in zip(gate_cuts, gate_cuts[1:]):
                if (x1 - x0) * 1000 / s.sc > 7.5:
                    s.align_dim(pr(edge.point(x0)), pr(edge.point(x1)), -10, True)
        if length(b - a) > 21 and len(metrics["fences"]) <= 10:
            s.align_dim(a, b, -outer_dist)
        if edge.code in outer:
            _pad_chain(s, pr, edge, outer[edge.code])
        if length(b - a) > 22:
            s.bubble(a + (b - a) * 0.19 - n * (outer_dist + 6.4), edge.code, 3.86, "DIM-FENCE", 3.22)
    clear = Clearance(s)
    for d in slabs:
        _slab_mark(pr, clear, d)
        edge = _pad_axis(d)
        if edge and outer.get(edge.code) is d:
            opts = list(_end_options(pr, edge, d["box"]))
            if opts:
                clear.place(opts)
                continue
        for along in (True, False):
            clear.place(_edge_options(d["box"], pr, along, "DIM-SLAB"))
        for ref, dist, a, b in d["refs"]:
            if dist < 0.01:
                continue
            clear.place(
                [
                    [(pr(a), pr(b), ref.normal, pr(a) + v * ref.axis, "DIM-FENCE", "", 2.42)]
                    for v in (0.0, 5.0, -5.0, 9.0, -9.0)
                ]
            )
    for d in trays:
        clear.place(_edge_options(d["box"], pr, True, "DIM-TRAY", d["tag"] + "  "))
    for d in trays:
        if d["source"] != "rail-axes-only":
            clear.place(_edge_options(d["box"], pr, False, "DIM-TRAY"))
    # Lift only the construction dashes behind lettering. Keep the measured outlines.
    for ent in list(s.m.query('LINE[layer=="POST"]')):
        a, b = s.paper(ent.dxf.start), s.paper(ent.dxf.end)
        u = unit(b - a)
        q = (clear.words - (a + b) / 2) @ np.column_stack([u, tangent90(u)])
        if np.any((abs(q[:, 0]) < length(b - a) / 2 + 0.7) & (abs(q[:, 1]) < 1.0)):
            s.m.delete_entity(ent)


def dimension_tables(s, metrics, box_rows, feet, legs):
    """Preserve coordinates, locating dimensions and measurement conventions on one A2 sheet."""
    x = 390
    w = 184
    slabs = metrics["slabs"]
    bases = metrics["bases"]
    trays = metrics["trays"]

    def size(d):
        return f"{mm(d['box'].length)} × {mm(d['box'].width)}"

    def distance(d, k=0):
        if len(d["refs"]) <= k:
            return "—"
        edge, gap, *_ = d["refs"][k]
        return f"{edge.code}   {mm(gap)}"

    def note(y, text, ly="NOTE", fs=3.54):
        s.text(x, y, text, min(fs, 182 / width(text, 1)), ly)

    s.subtitle(x, 375, "设备基台与围栏定位", w, "平面尺寸   /   mm")
    if slabs:
        four_sides = len(metrics["fences"]) == 4
        if four_sides:
            widths = [15, 32, 41, 24, 24, 24, 24]
            headings = ["标记", "基台编号", "长 × 宽"] + ["至 " + f.code for f in metrics["fences"]]
            rows = []
            for d in slabs:
                offsets = {f.code: str(mm(dist)) for f, dist, *_ in d["distances"]}
                rows.append(
                    [d["tag"], d["id"], size(d)] + [offsets.get(f.code, "—") for f in metrics["fences"]]
                )
        else:
            widths = [18, 40, 46, 40, 40]
            headings = ["标记", "基台编号", "长 × 宽", "最近围栏", "相邻围栏"]
            rows = [[d["tag"], d["id"], size(d), distance(d), distance(d, 1)] for d in slabs]

        def shade(j, i):
            if i < 3:
                return "SLAB" if i in (0, 2) else "LABEL"
            refs = slabs[j]["refs"]
            nearest = bool(refs) and (
                refs[0][0].code == metrics["fences"][i - 3].code if four_sides else i == 3
            )
            return "DIM-FENCE" if nearest else "LABEL"

        s.table(
            x,
            366,
            widths,
            headings,
            rows[:6],
            h=min(10.65, 43 / (min(len(rows), 6) + 1)),
            fs=3.81,
            cell=shade,
        )
        if not metrics["fences"]:
            basis = "暂无围栏定位，围栏距离留空。"
        elif s.site.get("boundary_source") == "candidate":
            basis = "F 为拟合围界候选。橙色为基台外缘至拟合线的最近垂距。"
        else:
            basis = "自基台外缘垂直量至围栏柱中心线。橙色标出每座基台的最近距离。"
        note(316, basis, "DIM-FENCE")
    else:
        note(348, "未提供基台外轮廓，尺寸待补录。")
    s.subtitle(x, 302.5, "走线架分段尺寸", w, "俯视投影   /   mm")
    rows = [
        [
            d["tag"],
            d["id"],
            str(mm(d["box"].length)),
            "—" if d["source"] == "rail-axes-only" else str(mm(d["box"].width)),
            str(mm(d["gap"])) if d["gap"] is not None else "—",
        ]
        for d in trays
    ]
    if rows:
        s.table(
            x,
            294,
            [19, 51, 37, 36, 41],
            ["标记", "段编号", "分段长", "外宽", "侧梁轴距"],
            rows[:7],
            h=min(9.56, 48 / (min(len(rows), 7) + 1)),
            fs=3.87,
            cell=lambda j, i: "DIM-TRAY" if i in (0, 2, 3) else "LABEL",
        )
        total = sum(d["box"].length for d in trays)
        basis = (
            "原数据仅含侧梁轴线，外宽待核。"
            if any(t["source"] == "rail-axes-only" for t in trays)
            else "外宽取两侧梁外缘间距。"
        )
        note(239.5, f"按未取整长度合计 {total:.3f} m。{basis}", "DIM-TRAY")
    else:
        note(274, "未提供两侧梁外缘，暂不标注外宽。")
    s.subtitle(x, 226, "室外设备定位", w, "局部坐标   /   m")
    if box_rows:
        s.table(
            x,
            218,
            [26, 63, 47.5, 47.5],
            ["标记", "构件编号", "E 东", "N 北"],
            box_rows[:10],
            h=min(8.12, 73.2 / (min(10, len(box_rows)) + 1)),
            fs=3.59,
            cell=lambda j, i: "INSET" if i == 0 else "LABEL",
        )
    else:
        note(198, "待补充室外设备轮廓。")
    s.subtitle(x, 132.8, "塔脚与外露基础", w, "坐标  m    /    尺寸  mm")
    rows = []
    for j, (leg, p) in enumerate(zip(legs, feet)):
        base = min(bases, key=lambda b: length(b["box"].center - p), default=None)
        if base and length(base["box"].center - p) > 0.1:
            base = None
        rows.append(
            [
                leg["id"],
                f"{p[0]:.3f}",
                f"{p[1]:.3f}",
                size(base) if base else "—",
                distance(base) if base else "—",
                str(mm(length(p - feet[(j + 1) % len(feet)]))) if len(feet) > 1 else "—",
            ]
        )
    if rows:
        s.table(
            x,
            124,
            [19, 29, 29, 39, 34, 34],
            ["编号", "E 东", "N 北", "外露长 × 宽", "最近围栏", "至下一脚"],
            rows[:6],
            h=min(9.04, 39 / (min(len(rows), 6) + 1)),
            fs=3.44,
        )
    else:
        note(105, "塔脚位置待复核。")
    note(80.6, "至下一脚按表中顺序循环量取中心距。最近围栏列以基础外缘起算。")
    s.line((x, 74), (x + w, 74), "GRID")
    for x0, ly, t in [
        (x, "SLAB", "基台外边"),
        (x + 48, "DIM-FENCE", "至围栏轴线"),
        (x + 101, "DIM-TRAY", "走线架"),
        (x + 143, "EQUIP", "箱柜"),
    ]:
        s.line((x0, 66), (x0 + 9.5, 66), ly)
        s.text(x0 + 13, 66, t, 3.35)
    note(57, "尺寸按平面投影分别取整。围栏轴线不代表用地红线。")
    note(48, "平面坐标以 O 为原点，视向 I、II 见 SC-03。外宽和分段长不用于下料。")
    if len(slabs) > 6 or len(trays) > 7 or len(box_rows) > 10 or len(legs) > 6:
        s.labels.append("Table capacity exceeded. See the full SC-01 measurement register.")
