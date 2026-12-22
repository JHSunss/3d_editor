"""Data-driven A2 plans and elevations. Projections share the same asset IDs."""

from __future__ import annotations

import itertools
import math

import numpy as np

from .cad import F, P, Sheet, devlayer, field, length, width
from .photos import SurveyError
from .scene import at_height, compass, device_vertices, validate


def scale_for(required):
    for v in (
        10,
        15,
        20,
        25,
        30,
        40,
        50,
        60,
        75,
        80,
        100,
        125,
        150,
        200,
        250,
        300,
        400,
        500,
        750,
        1000,
        1500,
        2000,
        5000,
    ):
        if v >= required:
            return v
    raise SurveyError("Input extends beyond the supported station scale. Check metres and the site origin.")


def heading(e):
    return (
        "—"
        if e.get("azimuth_deg") is None
        else f"{e['azimuth_deg']:.1f}°" + ("!" if e.get("angle_review") else "")
    )


def kind_name(e):
    return {"panel": "长板", "short": "短板", "dish": "微波", "box": "箱体", "unknown": "挂点"}[e["kind"]]


def estimate(e):
    return "?" if e.get("status") == "candidate" else ""


def title_text(s, x, y, text, span, ht=4.2, layer="LABEL", align="l", bold=True):
    size = min(ht, span / max(1, width(text, 1, bold)))
    s.text(x, y, text, size, layer, align, bold)


def choose_positions(items, low, high, spacing):
    """Order leaders by their y coordinate, pushing adjacent labels apart."""
    order = sorted(items, key=lambda a: a[1][1])
    if not order:
        return []
    gap = min(spacing, (high - low) / max(1, len(order) - 1))
    result = []
    prev = low - gap
    for i, (e, pt) in enumerate(order):
        yy = min(max(prev + gap, pt[1]), high - gap * (len(order) - i - 1))
        result.append((e, pt, yy))
        prev = yy
    return result


def label_devices(s, items, x, y_min, y_max, *, plan):
    if not items:
        return
    sides = {-1: [], 1: []}
    for e, pt in items:
        sides[1 if pt[0] >= x else -1].append((e, pt))
    for side, group in sides.items():
        if len(group) > 24:
            s.labels.append("Dense leaders. Inspect the equipment schedule and CAD layers.")
        full = (y_max - y_min) / max(1, len(group) - 1) > 12
        loc = "l" if side > 0 else "r"
        dx, reach = (92, 132) if plan else (32, 73)
        for e, pt, yy in choose_positions(group, y_min, y_max, 20 if plan else 14.4):
            ly = devlayer(e)
            a = P(x + side * dx, yy)
            b = P(x + side * reach, yy)
            s.poly([pt, a, b], "LEADER")
            s.dot(pt, 0.49, ly)
            first = e["id"] + estimate(e)
            if plan and e.get("sector"):
                first += "  /  " + e["sector"] + " 区"
            if not plan and e.get("support"):
                first += "  /  " + e["support"]
            x0 = a[0] + side * 1.3
            title_text(
                s, x0, yy + (3.62 if full else 2.3), first, reach - dx - 2, 4.02 if full else 3.1, ly, loc
            )
            if full:
                desc = []
                if plan and e.get("support"):
                    desc.append(e["support"])
                if not plan or e.get("azimuth_deg") is None:
                    desc.append(f"H {e['center'][2]:.2f} m")
                if e.get("azimuth_deg") is not None:
                    desc.append(heading(e))
                title_text(s, x0, yy - 3.65, "    ".join(desc), reach - dx - 2, 3.5, "NOTE", loc, False)


def note(s, x, y, t, limit=181):
    title_text(s, x, y, t, limit, 3.78, "NOTE", "l", False)


def marked_points(s, pts, pr, radius=0.145):
    for p in pts:
        s.circ(pr(F(p)), radius, "SAMPLE")


def bar(s, x, y):
    step = min(
        [0.1, 0.25, 0.5, 1.0, 2.0, 2.5, 5.0, 10.0, 25.0, 50.0], key=lambda t: abs(t * 1000 / s.sc - 17)
    )
    s.bar((x, y), step, 4)


def site_plan(site, out):
    from .plan_notes import Clearance, dimension_tables, draw_measurements
    from .site_dimensions import plan_measurements

    metrics = plan_measurements(site)
    detail = bool(metrics["slabs"] or metrics["trays"] or metrics["bases"])
    slab_tags = {item["id"]: item["tag"] for item in metrics["slabs"]}
    boundary = F(site["boundary"])
    legs = site["legs"] or site.get("marked_feet", [])
    feet = [F(a["foot"] if "foot" in a else a["points"][0][:2]) for a in legs]
    coords = [P(0, 0), *boundary, *feet]
    if not len(boundary):
        coords.extend(site.get("ground_points", []))
    for a in site["footprints"]:
        coords.extend(a["outline"])
    for p in site["routes"] + site["gates"]:
        coords.extend(p)
    for tray in site.get("trays", []):
        coords.extend(tray["outline"])
    pts = F(coords)
    sc = scale_for(max(np.ptp(pts, axis=0) * 1000 / [285, 274]) if len(pts) > 1 else 50)
    center = P(192, 213)
    origin = center - (pts.max(0) + pts.min(0)) * 0.5 * 1000 / sc

    def pr(p):
        return origin + F(p)[:2] * 1000 / sc

    caption = (
        "基台、围栏定位与走线架尺寸   /   SITE PLAN" if detail else "场地定位及地面设施   /   SITE PLAN"
    )
    s = Sheet(site, out, 1, "无线站点总平面图", caption, sc, origin, "Site_Layout")
    s.line((380, 39), (380, 388), "FRAME")
    s.text(20, 375, f"站区平面   /   1:{sc}", 4.77, "LABEL", "l", True)
    s.compass(351, 353, 1.12)
    s.text(351, 337, "参考北向", 3.45, "NOTE", "c")
    s.view_mark((186, 56), (0, 1), "I")
    s.view_mark((367, 213), (-1, 0), "II")
    bar(s, 30, 53)
    samples = [v for v in site.get("ground_points", []) if np.all(np.abs(pr(v) - center) < [150, 144])]
    marked_points(s, samples, pr)
    if len(boundary):
        sheetpts = F([pr(p) for p in boundary])
        mean = sheetpts.mean(0)
        for i, a in enumerate(sheetpts):
            b = sheetpts[(i + 1) % len(sheetpts)]
            if length(a - b) < 0.001:
                continue
            s.line(a, b, "SITE")
            v = b - a
            if not detail and length(v) > 21 and len(sheetpts) <= 10:
                sign = 1 if np.dot(P(-v[1], v[0]), (a + b) * 0.5 - mean) > 0 else -1
                s.align_dim(a, b, 13 * sign)
            s.rect(*(a - P(1.5, 1.5)), 3, 3, "SITE")
        for p in site.get("fence_posts", []):
            s.rect(*(pr(p) - P(1.1, 1.1)), 2.2, 2.2, "SITE")
        for g1, g2 in site["gates"]:
            a, b = pr(g1), pr(g2)
            if length(b - a) < 2:
                continue
            v = (b - a) / length(b - a)
            q = P(-v[1], v[0])
            if q @ ((a + b) / 2 - mean) > 0:
                q = -q
            s.line(a, b, "INSET")
            s.line(a + q * 1.7, b + q * 1.7, "INSET")
            s.text(*((a + b) * 0.5 + q * 9), "出入口", 3.78, "INSET", "c", True)
    for p in site["routes"]:
        s.poly([pr(a) for a in p], "CABLE")
    for item in site.get("trays", []):
        s.poly([pr(a) for a in item["outline"]], "TRAY-EDGE", True)
    box_rows = []
    cabinet_labels = []
    occupied = []
    for a in site["footprints"]:
        shape = F([pr(v) for v in a["outline"]])
        c = pr(a["center"]) if "center" in a else shape.mean(0)
        ground = a["kind"] in ("base", "slab")
        mark = slab_tags.get(a["id"], a["id"]) if ground else f"G{len(box_rows) + 1:02d}" + estimate(a)
        s.block(
            "SITE_" + a["id"],
            c,
            shape,
            ("SLAB" if a["kind"] == "slab" else "PAD")
            if ground
            else ("CANDIDATE" if estimate(a) else "EQUIP"),
            {
                "ASSET_ID": a["id"],
                "MARK": mark,
                "SITE_ID": site["name"],
                "STATUS": a.get("status", "measured"),
            },
        )
        if not ground:
            u, v = (c - origin) * sc / 1000
            box_rows.append([mark, a["id"], f"{u:.3f}", f"{v:.3f}"])
            if detail:
                cabinet_labels.append((c, shape, mark))
                continue
            span = np.ptp(shape, axis=0)
            offsets = [(0, 0)] if min(span) > 11 else []
            offsets.extend(
                [
                    (span[0] / 2 + 5.3, 0),
                    (-span[0] / 2 - 5.3, 0),
                    (0, span[1] / 2 + 4),
                    (0, -span[1] / 2 - 4),
                ]
            )
            label = next((c + o for o in offsets if all(length(c + o - p) > 10 for p in occupied)), c)
            occupied.append(label)
            s.text(*label, mark, 3.53, "INSET", "c", True)
    s.circ(origin, 1.5, "INSET")
    for v in (P(3, 0), P(0, 3)):
        s.line(origin - v, origin + v, "INSET")
    s.text(*(origin + P(0, 6)), "O", 3.8, "INSET", "c", True)
    for f, leg in zip(feet, legs):
        p = pr(f)
        u = (p - origin) / max(length(p - origin), 0.001)
        s.circ(p, 1.9, "TOWER")
        for v in (P(2.9, 0), P(0, 2.9)):
            s.line(p - v, p + v, "TOWER")
        basis = [item["box"] for item in metrics["bases"] if length(item["box"].center - f) < 0.1]
        start = max(
            10.0, max((length(b.center - b.corner(1, 1)) * 1000 / sc + 4.4 for b in basis), default=0.0)
        )
        for dist in (start, start + 4, start + 8, start + 12):
            pos = p + dist * u if length(u) else p + P(8, 0)
            if all(length(pos - z) > 9 for z in occupied):
                break
        s.text(*pos, leg["id"], 3.75, "LABEL", "c", True)
        occupied.append(pos)
    if len(feet) >= 3:
        order = sorted(range(len(feet)), key=lambda i: math.atan2(feet[i][1], feet[i][0]))
        for i, j in zip(order, order[1:] + order[:1]):
            s.dash(pr(feet[i]), pr(feet[j]), "POST", 3, 1.5)
        # Locate one measured baseline above the longest near-horizontal edge.
        a, b = max(itertools.combinations([pr(f) for f in feet], 2), key=lambda p: abs(p[1][0] - p[0][0]))
        if length(b - a) > 18:
            if a[0] > b[0]:
                a, b = b, a
            sign = 1 if ((a + b) / 2 - origin) @ P(a[1] - b[1], b[0] - a[0]) > 0 else -1
            s.align_dim(a, b, 15 * sign)
    if detail:
        s.plan_metrics = metrics
        ink = Clearance(s)
        for c, shape, mark in cabinet_labels:
            label = ink.tag(c, shape, mark, occupied)
            occupied.append(label)
            s.text(*label, mark, 3.53, "INSET", "c", True)
            ink.update()
        draw_measurements(s, pr, metrics)
        dimension_tables(s, metrics, box_rows, feet, legs)
        return s.finish()
    x = 390
    s.subtitle(x, 375, "室外设备定位", 184, "中心坐标   /   m")
    rows = box_rows[:10] or [["—", "暂无已标识设备", "—", "—"]]
    s.table(
        x,
        367,
        [27, 67, 45, 45],
        ["标记", "构件编号", "E 东", "N 北"],
        rows,
        h=min(12, 104 / (len(rows) + 1)),
        fs=3.83,
    )
    if not box_rows:
        s.lines(
            x,
            325,
            [
                "浅色采样点来自多视角特征轨迹。",
                "未标识的区域保留空白，不推定设备用途。",
                "可在照片复核页补录柜体或机房外轮廓。",
            ],
            3.82,
            10,
        )
    s.subtitle(x, 250, "塔脚与参考点", 184, "局部坐标   /   m")
    rows = [["O", "0.000", "0.000", "—"]]
    for i, (f, leg) in enumerate(zip(feet, legs)):
        dist = length(f - feet[(i + 1) % len(feet)]) if len(feet) > 1 else None
        rows.append([leg["id"], field(f[0]), field(f[1]), field(dist) or "—"])
    s.table(
        x,
        242,
        [35, 46, 46, 57],
        ["编号", "E 东", "N 北", "至下一塔脚"],
        rows[:7],
        h=min(12, 88 / (len(rows) + 1)),
        fs=3.92,
    )
    s.subtitle(x, 143, "图例与说明", 184)
    for xx, yy, ly, tag in [
        (x, 128, "SITE", "围栏或边界"),
        (x + 91, 128, "EQUIP", "地面设施"),
        (x, 117, "CABLE", "走线架"),
        (x + 91, 117, "PAD", "基础及基台"),
    ]:
        s.line((xx, yy), (xx + 13, yy), ly)
        s.text(xx + 17, yy, tag, 3.77)
    boundary_note = (
        "四边形为自动拟合的围界候选，未确认站界。"
        if site.get("boundary_source") == "candidate"
        else "已示边界来自模型或点选记录，未核定权属。"
    )
    info = [
        boundary_note if len(boundary) else "未提供已核围栏，图示范围不代表站界。",
        "视向 I、II 分别对应 SC-03 的两个立面。",
        "塔脚按表中顺序循环计算中心距。" if feet else "未能可靠分离塔脚，未标注中心距。",
        "基台与走线架缺少外缘数据时，可在复核页补录角点。",
        "问号标记未分类的候选轮廓，外形与用途待核。"
        if len(box_rows) <= 10
        else "仅列出前 10 项，全部构件见 site.json。",
    ]
    for i, t in enumerate(info):
        note(s, x, 101 - 11 * i, f"{i + 1:02d}    " + t)
    return s.finish()


def tiers(site):
    """Choose the strongest gap between panel centres, retaining whole mount groups."""
    devices = site["devices"]
    a = [d for d in devices if d["kind"] in ("panel", "short")]
    heights = sorted(d["center"][2] for d in (a or devices))
    cut = -math.inf
    if len(heights) > 1:
        gaps = np.diff(heights)
        i = int(gaps.argmax())
        if gaps[i] > 0.9:
            cut = (heights[i] + heights[i + 1]) * 0.5
    owners = {d["support"]: int(d["center"][2] < cut) for d in a if d.get("support")}
    layers = [[], []]
    for d in devices:
        i = (
            owners.get(d.get("support"), int(d["center"][2] < cut))
            if d["kind"] == "box"
            else int(d["center"][2] < cut)
        )
        layers[i].append(d)
    top = site["top_m"] or max(heights or [1])
    z = [
        float(
            np.median(
                [d["center"][2] for d in row if d["kind"] in ("panel", "short")]
                or [d["center"][2] for d in row]
            )
        )
        if row
        else top * factor
        for row, factor in zip(layers, (0.89, 0.70))
    ]
    if not layers[1] and z[0] <= z[1]:
        z[1] = 0.72 * z[0]
    return layers, z


def plan_layout(site, out):
    layers, z = tiers(site)
    legs = site["legs"]
    allxy = [P(0, 0)]
    for d in site["devices"]:
        allxy.extend(device_vertices(d)[:, :2])
    for a in site["mounts"]:
        allxy.extend(F(a["points"])[:, :2])
    for h in z:
        for leg in legs:
            pt = at_height(leg["points"], h)
            if pt is not None:
                allxy.append(pt)
    cloud = F(site.get("tower_points", []))
    if len(cloud) and not site["devices"]:
        allxy.extend(cloud[cloud[:, 2] >= min(z) - 1, :2])
    required = np.max(np.abs(allxy), axis=0) * 1000 / [90, 95]
    sc = scale_for(max(max(required), 20))
    centers = (P(154, 236), P(441, 236))
    s = Sheet(
        site,
        out,
        2,
        "无线铁塔设备平面图",
        "天线分层俯视   /   PLAN BY MOUNTING LEVEL",
        sc,
        centers[0],
        "Tower_Layout",
    )
    s.line((297, 39), (297, 388), "FRAME")
    s.line((10, 116), (584, 116), "FRAME")
    for i, (h, row, center) in enumerate(zip(z, layers, centers)):
        x, y = center

        def pr(pt):
            return center + F(pt)[:2] * 1000 / sc

        label = ("上层设备" if not i else "下层设备") if row else "塔身参考截面"
        s.text(x, 376.5, label, 5.36, "LABEL", "c", True)
        s.text(x, 365.8, f"参考高度 +{h:.2f} m    /    {len(row)} 项设备或候选", 3.95, "NOTE", "c")
        s.compass(x - 114, 336, 1.05)
        bar(s, x - 122, 126)
        s.view_mark((x + 122, 140), (-1, 0), "II")
        s.view_mark((x + 94, 132), (0, 1), "I")
        if len(cloud):
            pts = cloud[
                (np.abs(cloud[:, 2] - h) < 1.0) & (np.max(np.abs(cloud[:, :2]), axis=1) * 1000 / sc < 88)
            ]
            marked_points(s, pts, pr, 0.125)
        pts = [(a["id"], pr(pt)) for a in legs if (pt := at_height(a["points"], h)) is not None]
        pts.sort(key=lambda p: math.atan2(p[1][1] - y, p[1][0] - x))
        if len(pts) >= 3:
            s.poly([p for _, p in pts], "TOWER", True)
            a, b = max(
                itertools.combinations([p for _, p in pts], 2),
                key=lambda pair: abs(pair[0][0] - pair[1][0]),
            )
            if length(a - b) > 19:
                if a[0] > b[0]:
                    a, b = b, a
                sign = -1 if ((a + b) / 2 - center) @ P(a[1] - b[1], b[0] - a[0]) > 0 else 1
                s.align_dim(a, b, 12 * sign)
        for k, p in pts:
            s.circ(p, 1.84, "TOWER")
            s.circ(p, 0.87, "TOWER")
            radial = p - center
            if length(radial) > 10:
                place = p - radial / length(radial) * 8.0
                s.text(*place, k, 3.5, "LABEL", "c", True)
        for mount in site["mounts"]:
            pp = F(mount["points"])
            a = pp[:, 2]
            if a.min() <= h <= a.max() or any(d.get("support") == mount["id"] for d in row):
                s.circ(pr(pp.mean(0)), 1.3, "POST")
        for line in site["members"]:
            ar = F(line)
            if np.ptp(ar[:, 2]) < 0.2 and abs(ar[:, 2].mean() - h) < 1.3:
                p = [pr(t) for t in line]
                if max(max(abs(t - center)) for t in p) < 100:
                    s.poly(p, "BRACE")
        s.dash(center - P(15, 0), center + P(15, 0))
        s.dash(center - P(0, 15), center + P(0, 8))
        s.circ(center, 1.41, "POST")
        s.text(x - 3.9, y - 4.1, "O", 3.43, "NOTE", "r")
        items = []
        for d in row:
            c, shape = s.device(d, pr, "UP" if not i else "LOW")
            items.append((d, c))
            if d.get("azimuth_deg") is not None:
                v = compass(d["azimuth_deg"])
                start = c + v * (np.max((shape - c) @ v) + 1.0)
                s.arrow(start, start + v * (11 if d["kind"] == "dish" else 15), devlayer(d), 2.85)
        label_devices(s, items, x, 152, 351, plan=True)
        if not row:
            s.text(x, 143, "该层暂无可定位设备，保留参考截面。", 3.65, "NOTE", "c")
    x = 19
    s.subtitle(x, 105.5, "面板分组与朝向", 268, "顺时针自北起算   /   °")
    table = []
    for g in ("A", "B", "C"):
        line = [g]
        for row in layers:
            ds = [e for e in row if e.get("sector") == g]
            line.append(
                "   ·   ".join(d["id"] + estimate(d) + "  " + heading(d) for d in ds[:3])
                + ("  …" if len(ds) > 3 else "")
                or "—"
            )
        table.append(line)
    s.table(
        x,
        97,
        [26, 121, 121],
        ["暂分区", "上层面板", "下层面板"],
        table,
        11.7,
        3.8,
        cell=lambda j, i: "SEC-" + "ABC"[j] + "-RF" if i == 0 else "LABEL",
    )
    x = 307
    s.subtitle(x, 105.5, "图例与投影说明", 267, "视向 I、II 见 SC-03")
    for xx, lab, key in [
        (x, "A 区", "SEC-A-RF"),
        (x + 41, "B 区", "SEC-B-RF"),
        (x + 82, "C 区", "SEC-C-RF"),
        (x + 123, "微波天线", "MW"),
        (x + 181, "箱体或候选", "RADIO"),
    ]:
        s.line((xx, 91), (xx + 11, 91), key)
        s.text(xx + 15, 91, lab, 3.82)
    for j, t in enumerate(
        [
            "各层为组合投影，参考高度用于确定塔腿截面。照片估计的抱杆与支承关系均待核。",
            "问号为候选，感叹号提示角度需重点复核。空值不作零值处理。浅灰点为可见特征点。",
            "分组依据估计方位或输入台账，靠近分界的目标需核对站方扇区编号。",
            "设备编号与 SC-03 一致。同一目标在多个视图中出现，按编号清点。",
        ]
    ):
        note(s, x, 79.8 - 10 * j, f"0{j + 1}    " + t, 266)
    return s.finish()


def profiles(s, site, panels):
    s.subtitle(396, 376, "分扇区天线侧视", 178, "各面板前向朝右")
    groups = [
        [d for d in panels if d.get("sector") == g and d.get("azimuth_deg") is not None] for g in "ABC"
    ]
    avail = [d for group in groups for d in group]
    if not avail:
        s.lines(
            396,
            352,
            [
                "暂无足够证据确定面板朝向。",
                "可在照片复核页点选前面板三个角点，",
                "或在站点数据中补录复核后的设备参数。",
            ],
            4.22,
            12,
        )
        return
    arrays = [device_vertices(d) for d in avail]
    zs = np.concatenate([q[:, 2] for q in arrays])
    low, high = zs.min(), zs.max()
    mounts = {m["id"]: m for m in site["mounts"]}
    scale = scale_for(max((high - low) * 1000 / 66, 60))
    base = 320 - (high + low) * 500 / scale
    for k, row in enumerate(groups):
        left = 406 + k * 56
        if k:
            s.line((left, 280), (left, 366))
        s.text(left + 28, 362, "ABC"[k] + " 区", 4.36, "SEC-" + "ABC"[k] + "-RF", "c", True)
        # Stack panels in lanes when they overlap in height.
        occupied = [[], []]
        for d in sorted(row, key=lambda d: -d["center"][2]):
            c = F(d["center"])
            v = compass(d["azimuth_deg"])
            z = base + c[2] * 1000 / scale
            half = max(np.ptp(device_vertices(d)[:, 2]) * 500 / scale, 5.2)
            lane = next(
                (j for j, prev in enumerate(occupied) if all(abs(z - u) > half + w + 0.5 for u, w in prev)),
                None,
            )
            if lane is None:
                continue
            occupied[lane].append((z, half))
            anchor = left + 8 + lane * 27

            def side(p):
                return P(anchor + (p[:2] - c[:2]) @ v * 1000 / scale, base + p[2] * 1000 / scale)

            m = mounts.get(d.get("support"))
            if m:
                a, b = map(side, F(m["points"])[[0, -1]])
                a[1], b[1] = np.clip([a[1], b[1]], 281, 357)
                if max(abs(a[0] - anchor), abs(b[0] - anchor)) < 8:
                    s.line(a, b, "POST")
            cen, _ = s.device(d, side, "SIDE")
            s.line(cen, cen + P(3.8, 0), "LEADER")
            title_text(s, anchor + 4, z + 2.6, d["id"] + estimate(d), 14.8, 3.22, devlayer(d))
            s.text(
                anchor + 4,
                z - 3,
                field(d.get("tilt_deg"), 1) + "°" if d.get("tilt_deg") is not None else "—",
                3.01,
                "NOTE",
            )
    note(s, 396, 274.5, f"局部示意 1:{scale}。标注为机械下倾，横向排布不表示间距。")


def elevation(site, out):
    all_dev = site["devices"]
    tower_cloud = F(site.get("tower_points", []))
    all_points = [P(0, 0).tolist() + [0.0]]
    for leg in site["legs"] + site["mounts"]:
        all_points.extend(leg["points"])
    for m in site["members"]:
        all_points.extend(m)
    for d in all_dev:
        all_points.extend(device_vertices(d))
    if site["tip"]:
        all_points.extend(site["tip"])
    all_points.extend(tower_cloud)
    q = F(all_points)
    top = site["top_m"]
    max_z = max(np.max(q[:, 2]), top or 0)
    sc = scale_for(max(max_z * 1000 / 329, np.max(np.abs(q[:, :2])) * 1000 / 30, 20))
    yb = 54.0
    xs = (105, 295)
    s = Sheet(
        site,
        out,
        3,
        "无线铁塔侧视图",
        "整塔双立面与设备挂载   /   VIEWS & SCHEDULE",
        sc,
        (xs[0], yb),
        "Tower_Elevations",
    )
    s.line((200, 39), (200, 388), "FRAME")
    s.line((387, 39), (387, 388), "FRAME")
    panels = [d for d in all_dev if d["kind"] in ("panel", "short")]
    radios = [d for d in all_dev if d["kind"] == "box"]
    others = [d for d in all_dev if d not in panels and d not in radios]
    for i, xc in enumerate(xs):

        def pr(p):
            return P(xc + p[i] * 1000 / sc, yb + p[2] * 1000 / sc)

        s.bubble((xc - 68, 368), ("I", "II")[i], 4.8, "INSET", 4.4)
        s.text(xc - 59, 368, ("自南向北   /   E–Z", "自东向西   /   N–Z")[i], 4.15, "LABEL", "l", True)
        s.line((xc - 38, yb), (xc + 38, yb), "TOWER")
        for d in range(-33, 35, 4):
            s.line((xc + d, yb), (xc + d - 1.7, yb - 1.6))
        if len(tower_cloud):
            marked_points(s, tower_cloud, pr, 0.095)
        for m in site["members"]:
            s.poly([pr(p) for p in m], "BRACE")
        for seg in site["legs"] + site["mounts"]:
            leg = seg in site["legs"]
            s.poly([pr(p) for p in seg["points"]], "TOWER" if leg else "POST")
            if leg and seg.get("foot") is not None:
                a = pr([*seg["foot"], 0])
                s.line(a, pr(seg["points"][0]), "PAD")
        for o in site["footprints"]:
            if o["kind"] == "base":
                ar = F(o["outline"])[:, i] * 1000 / sc + xc
                s.line((ar.min(), yb + 0.7), (ar.max(), yb + 0.7), "TOWER")
        if site["tip"]:
            s.poly([pr(p) for p in site["tip"]], "TOWER")
        items = []
        for d in all_dev:
            center, _ = s.device(d, pr, ("V1_EZ", "V2_NZ")[i])
            if (d["kind"] == "box") == bool(i):
                items.append((d, center))
        label_devices(s, items, xc, 82, 342, plan=False)
        # Accessories are a separate layer of evidence, not counted as radios.
        if site.get("accessories"):
            aux = {
                "LIGHT": "附属灯臂",
                "DECK-1": "检修平台",
                "DOME-1": "圆顶附件 1",
                "DOME-2": "圆顶附件 2",
                "FREE-ARM": "短横臂",
            }
            for a in site["accessories"]:
                if a["id"] not in aux or i != int(a["id"] in ("FREE-ARM", "DECK-1")):
                    continue
                pt = pr(a["center"])
                if not 73 < pt[1] < 256:
                    continue
                direction = 1 if pt[0] > xc else -1
                s.leader(
                    pt,
                    (xc + 32 * direction, pt[1]),
                    (xc + 71 * direction, pt[1]),
                    aux[a["id"]],
                    f"H  {a['center'][2]:.2f} m",
                    "POST",
                )
        height = max(p[2] for p in site["tip"]) if not i and site["tip"] else top
        if height:
            target = (
                pr(max(site["tip"], key=lambda a: a[2])) if not i and site["tip"] else pr((0, 0, height))
            )
            s.native_dim((xc - 38, yb), target, (xc - 82.5, yb), vertical=True)
            mode = (
                ("顶部细杆估计" if site["source"] == "photo" else "接闪杆顶")
                if not i and site["tip"]
                else ("塔身顶" if site["source"] != "photo" else "可见顶估计")
            )
            dest = max(355, min(target[1], 380))
            s.leader(target, (xc + 31, dest), (xc + 76, dest), f"{mode}  +{height:.2f} m", "", "POST")
        s.text(xc + 42, yb + 1.5, "±0.00 m", 3.62, "NOTE")
        s.text(xc, 46.5, "天线与挂点标注" if not i else "箱体标注", 3.87, "NOTE", "c")
        sx = xc + 84 if not i else xc + 82
        span = (max_z + 0.001) * 1000 / sc
        s.line((sx, yb), (sx, yb + span), "GRID")
        inc = next(a for a in [0.25, 0.5, 1, 2, 5, 10, 20, 50, 100, 250] if a * 1000 / sc >= 7)
        for n, z in enumerate(np.arange(0, max_z + 0.001, inc)):
            y = yb + z * 1000 / sc
            half = 0.93 if n % 5 else 1.94
            s.line((sx - half, y), (sx + half, y), "GRID" if n % 5 else "AXIS")
            if n % 5 == 0:
                s.text(sx - 3.2, y, f"{z:g} m", 3.1, "NOTE", "r")
    profiles(s, site, panels)
    x = 396
    w = 178
    s.subtitle(x, 263.4, "天线与挂点", w, "H 为参考点高度")
    arr = sorted(panels + others, key=lambda d: (d.get("sector") or "Z", -d["center"][2]))[:13]
    rows = [
        [
            d["id"] + estimate(d),
            d.get("sector") or "—",
            d.get("support") or "—",
            field(d["center"][2], 2),
            (field(d.get("azimuth_deg"), 1) or "—") + ("!" if d.get("angle_review") else ""),
            field(d.get("tilt_deg"), 1) or "—",
        ]
        for d in arr
    ]
    s.table(
        x,
        255.7,
        [37, 17, 35, 28, 31, 30],
        ["编号", "分区", "抱杆", "H (m)", "方位 (°)", "机倾 (°)"],
        rows,
        min(10.8, 101 / (len(rows) + 1)),
        3.76,
        cell=lambda j, i: devlayer(arr[j]) if i < 2 else "LABEL",
    )
    if not rows:
        note(s, x, 227, "无可靠目标。请参照照片补录挂点。")
    s.subtitle(x, 145.5, "箱体定位", w, "功能与型号须核铭牌")
    rows = []
    half = math.ceil(min(14, len(radios)) / 2)
    for j in range(half):
        row = []
        for k in (j, j + half):
            if k >= len(radios):
                row.extend([""] * 3)
                continue
            e = radios[k]
            row.extend([e["id"] + estimate(e), e.get("support") or "—", field(e["center"][2], 2)])
        rows.append(row)
    s.table(
        x,
        137.6,
        [32, 27, 30, 32, 27, 30],
        ["编号", "抱杆", "H (m)"] * 2,
        rows,
        min(10, 55 / (len(rows) + 1)),
        3.6,
        cell=lambda j, i: "RADIO" if i in (0, 3) else "LABEL",
    )
    if not rows:
        note(s, x, 109, "当前没有已定位的箱体。")
    for j, t in enumerate(
        [
            "立面 I 引注天线与挂点，立面 II 引注箱体。按设备编号去重。",
            "问号为候选，感叹号提示角度需重点复核。机倾指机械下倾。",
            "照片识别取可见轮廓参考点，复核模型取外壳中心。",
            "表内按可用空间列示，完整参数与证据编号见 equipment.csv。",
        ]
    ):
        note(s, x, 73.4 - j * 8.58, t, 178)
    return s.finish()


def plot_set(site, out):
    validate(site)
    return [site_plan(site, out), plan_layout(site, out), elevation(site, out)]
