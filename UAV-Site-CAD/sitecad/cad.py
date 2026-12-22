"""CAD primitives in A2 paper millimetres. Output uses 1:1 model millimetres."""

from __future__ import annotations

import math
import os
from pathlib import Path

import ezdxf
import numpy as np
from ezdxf import units
from ezdxf.enums import TextEntityAlignment as TA
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from .photos import SurveyError
from .scene import device_vertices, hull


def F(p):
    return np.asarray(p, dtype=float)


def P(x, y):
    return np.array([x, y], float)


fonts = []


def setup_fonts():
    if fonts:
        return
    folder = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    custom = os.environ.get("SITECAD_FONT")
    if custom and not Path(custom).is_file():
        raise SurveyError("SITECAD_FONT must point to a Chinese TrueType file")
    for suffix, filename in [("Regular", "msyh.ttc"), ("Bold", "msyhbd.ttc")]:
        path = Path(custom) if custom else folder / filename
        if path.is_file():
            face = TTFont("SiteCAD-" + suffix, str(path), subfontIndex=0)
            fm.registerFont(face)
            fonts.append(face.fontName)
        else:
            fm.registerFont(UnicodeCIDFont("STSong-Light"))
            fonts.append("STSong-Light")


def width(t, h, bold=False):
    setup_fonts()
    return fm.stringWidth(t, fonts[int(bold)], h)


def require(ok, context):
    if not ok:
        raise SurveyError("CAD check failed: " + str(context))


L = {
    "FRAME": (7, "1D3549", 0.32, "Page outline and title"),
    "GRID": (9, "ACBFC8", 0.14, "Table lines and secondary axes"),
    "LABEL": (7, "182E41", 0.18, "Titles and asset labels"),
    "NOTE": (8, "435F70", 0.17, "Notes and references"),
    "TRACE": (32, "955014", 0.30, "Photo interpretation or unresolved geometry"),
    "LEADER": (8, "5C7886", 0.18, "Leader geometry"),
    "TOWER": (7, "334C5D", 0.45, "Main legs and columns"),
    "BRACE": (8, "7B8E9A", 0.18, "Tower lattice"),
    "POST": (155, "456984", 0.29, "Supports and pipes"),
    "SITE": (7, "324B5C", 0.36, "Visible fence and building outline"),
    "PAD": (135, "77939D", 0.26, "Concrete base and slab outline"),
    "SLAB": (134, "036E68", 0.44, "Equipment slab perimeter"),
    "DIM-SLAB": (134, "00645D", 0.21, "Equipment slab outer dimensions in plan"),
    "DIM-FENCE": (32, "A55216", 0.20, "Slab edge to fence post centreline"),
    "DIM-TRAY": (144, "185793", 0.20, "Tray plan length and width over side channels"),
    "TRAY-EDGE": (144, "215B90", 0.32, "Tray outside edges"),
    "CABLE": (153, "4E6F93", 0.22, "Outdoor cable tray"),
    "RADIO": (32, "B25819", 0.42, "Box candidate requiring nameplate"),
    "RF": (134, "00776F", 0.48, "Panel antenna geometry"),
    "SHORT": (205, "79549D", 0.44, "Candidate short panel"),
    "MW": (142, "235FA1", 0.44, "Microwave antenna"),
    "BEARING": (134, "00776F", 0.27, "North and direction arrows"),
    "CHECK": (32, "A5500D", 0.23, "To be confirmed"),
    "DIM": (155, "355D71", 0.19, "Dimension in mm from explicit reference"),
    "EST": (32, "91541F", 0.19, "Dimension in mm from the fitted model"),
    "INSET": (134, "006D67", 0.23, "Plot key and accent"),
    "EQUIP": (134, "08766F", 0.38, "Cabinets and identified equipment"),
    "VIEWPORT": (8, "99A2A8", 0.13, "Non-plot viewport"),
    "DATA": (8, "99A2A8", 0.13, "Non-plot asset attributes"),
}
for sec, v in zip("ABC", [(134, "00796D"), (143, "2365A3"), (205, "7951A0")]):
    for t in ["RF", "SHORT"]:
        L["SEC-" + sec + "-" + t] = (v[0], v[1], 0.54, "Estimated azimuth group " + sec + " / " + t)
L["MW"] = (155, "173E64", 0.55, "Microwave reflector")
L["AXIS"] = (153, "42697E", 0.19, "Centre lines and elevations")
L["TITLE"] = (7, "122E42", 0.50, "Title frame")
L["EXTENT"] = (9, "AEC1C9", 0.16, "Reference grids")
L["RADIO"] = (32, "AC501E", 0.42, "Box candidate requiring nameplate")


def length(v):
    return float(np.linalg.norm(v))


def unit(v):
    return F(v) / max(length(v), 1e-10)


def perp(v):
    return np.array([-v[1], v[0]])


L["SAMPLE"] = (9, "A3B4BC", 0.13, "Selected multi-view tracks, unclassified")
L["CANDIDATE"] = (32, "AC501E", 0.43, "Unverified candidates")


def devlayer(e):
    if e["kind"] == "box":
        return "RADIO"
    if e["kind"] == "dish":
        return "MW"
    if e["kind"] == "unknown":
        return "CANDIDATE"
    kind = "SHORT" if e["kind"] == "short" else "RF"
    return "SEC-" + e["sector"] + "-" + kind if e.get("sector") in ("A", "B", "C") else kind


def field(v, precision=3):
    return "" if v is None else f"{v:.{precision}f}"


class Sheet:
    def __init__(self, site, out, no, title, source, scale, origin, slug):
        setup_fonts()
        self.site = site
        self.no = no
        self.code = f"{no:02d}"
        self.title = title
        self.sc = scale
        self.org = F(origin)
        self.file = out / "DXF" / (self.code + "_" + slug + ".dxf")
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.labels = []
        self.dims = []
        self.doc = d = ezdxf.new("R2010", setup=True, units=units.MM)
        self.m = d.modelspace()
        self.expected = {}
        for key, (idx, _colour, lw, desc) in L.items():
            if no != 1 and key in {"SLAB", "TRAY-EDGE", "DIM-TRAY", "DIM-FENCE", "DIM-SLAB"}:
                continue
            ly = d.layers.new(
                key,
                dxfattribs={
                    "color": idx,
                    "lineweight": min(
                        [13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60], key=lambda i: abs(lw * 100 - i)
                    ),
                },
            )
            ly.description = desc
            if key in ["VIEWPORT", "DATA"]:
                ly.dxf.plot = 0
        # ACI supports both dark and light CAD drawing backgrounds. The paper preview uses the hex palette.
        for sty, bold, file in [("CN", False, "msyh.ttc"), ("CNB", True, "msyhbd.ttc")]:
            st = d.styles.new(sty, dxfattribs={"font": file})
            st.set_extended_font_data("Microsoft YaHei", bold=bold)
        dimsty = d.dimstyles.duplicate_entry("EZDXF", "SITE-MM")
        dimsty.dxf.dimtxsty = "CN"
        for key, val in {
            "dimscale": scale,
            "dimtxt": 2.96,
            "dimasz": 1.4,
            "dimtad": 1,
            "dimdec": 0,
            "dimgap": 1.05,
            "dimexo": 0.9,
            "dimexe": 2.0,
            "dimlfac": 1,
            "dimtsz": 1.17,
            "dimpost": "<>",
        }.items():
            setattr(dimsty.dxf, key, val)
        d.header["$MEASUREMENT"] = 1
        d.header["$LUNITS"] = 2
        d.header["$LUPREC"] = 1
        d.header["$DIMSCALE"] = scale
        d.header["$PDMODE"] = 0
        d.header["$DIMSTYLE"] = "SITE-MM"
        d.header["$TEXTSTYLE"] = "CN"
        self.frame(source)

    def world(self, p):
        return tuple((F(p) - self.org) * self.sc)

    def paper(self, p):
        return F(p)[:2] / self.sc + self.org

    def line(self, a, b, layer="GRID"):
        if length(F(a) - F(b)) > 0.002:
            self.m.add_line(self.world(a), self.world(b), dxfattribs={"layer": layer})

    def poly(self, pts, layer="FRAME", close=False):
        pts = [self.world(p) for p in pts]
        return self.m.add_lwpolyline(pts, close=close, dxfattribs={"layer": layer})

    def rect(self, x, y, w, h, layer="FRAME"):
        self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], layer, True)

    def circ(self, p, ra, layer="FRAME"):
        self.m.add_circle(self.world(p), ra * self.sc, dxfattribs={"layer": layer})

    def dot(self, p, ra=0.55, layer="LEADER"):
        self.circ(p, ra, layer)
        self.circ(p, ra / 2, layer)

    def dash(self, a, b, layer="GRID", stroke=2.4, gap=1.6):
        a, b = F(a), F(b)
        v = b - a
        u = unit(v)
        for t in np.arange(0, length(v), stroke + gap):
            self.line(a + t * u, a + min(t + stroke, length(v)) * u, layer)

    def arrow(self, a, b, layer="BEARING", size=2):
        a, b = F(a), F(b)
        v = unit(b - a)
        self.line(a, b, layer)
        self.poly([b - size * v + 0.39 * size * perp(v), b, b - size * v - 0.39 * size * perp(v)], layer)

    def text(self, x, y, t, h=3.1, layer="LABEL", align="l", bold=False, rot=0):
        if not t:
            return
        t = str(t)
        require(not any(ord(c) < 32 for c in t), "Control character in label")
        p = self.world((x, y))
        ent = self.m.add_text(
            t,
            height=h * self.sc * 0.765,
            rotation=rot,
            dxfattribs={"layer": layer, "style": "CNB" if bold else "CN"},
        )
        ent.set_placement(
            p, align={"l": TA.MIDDLE_LEFT, "c": TA.MIDDLE_CENTER, "r": TA.MIDDLE_RIGHT}[align]
        )
        return ent

    def lines(self, x, y, arr, h=3.16, step=6.45, layer="NOTE"):
        for i, t in enumerate(arr):
            self.text(x, y - i * step, t, h, layer)

    def native_dim(self, a, b, base, vertical=False, estimate=False):
        layer = "EST" if estimate else "DIM"
        dd = self.m.add_linear_dim(
            base=self.world(base),
            p1=self.world(a),
            p2=self.world(b),
            angle=90 if vertical else 0,
            dimstyle="SITE-MM",
            dxfattribs={"layer": layer},
        )
        dd.render()
        self.dims.append(round(dd.dimension.get_measurement(), 4))

    def block(self, key, c, shape, layer, attrs):
        if key in self.expected:
            raise SurveyError("Duplicate block: " + key)
        b = self.doc.blocks.new(key)
        if len(shape) > 1:
            b.add_lwpolyline((np.asarray(shape) - c) * self.sc, close=len(shape) > 2)
        else:
            # Symbol for a point pick, not a physical housing size.
            b.add_circle((0, 0), self.sc * 1.4)
            for t in ([2.1, 0], [0, 2.1]):
                b.add_line(-F(t) * self.sc, F(t) * self.sc)
        for tag in attrs:
            b.add_attdef(
                tag, insert=(0, 0), height=self.sc, dxfattribs={"flags": 1, "layer": "DATA", "style": "CN"}
            )
        ent = self.m.add_blockref(key, self.world(c), dxfattribs={"layer": layer})
        ent.add_auto_attribs(attrs)
        self.expected[key] = (self.world(c), attrs)

    def device(self, e, proj, view):
        c = proj(F(e["center"]))
        shape = hull([proj(p) for p in device_vertices(e)])
        x, y, z = e["center"]
        attrs = {
            "EQUIP_ID": e["id"],
            "VIEW": view,
            "MOUNT_ID": e.get("support") or "",
            "HEIGHT_M": field(z, 4),
            "AZ_DEG": field(e.get("azimuth_deg")),
            "MECH_DEG": field(e.get("tilt_deg")),
            "ELEC_DEG": field(e.get("electrical_deg")),
            "GROUP_EST": e.get("sector") or "",
            "STATUS": e["status"],
            "EVIDENCE": ",".join(e.get("evidence", []))[:240],
            "TYPE": e["kind"],
            "SITE_ID": self.site["name"],
            "REFERENCE": e.get("reference", "center"),
            "ANGLE_NOTE": e.get("angle_review", ""),
            "POST_STATUS": e.get("support_status", ""),
            "EAST_M": field(x, 4),
            "NORTH_M": field(y, 4),
        }
        self.block(view + "_" + e["id"], c, shape, devlayer(e), attrs)
        return c, shape

    def finish(self):
        d = self.doc
        s = self.sc
        d.set_modelspace_vport(451 * s, center=self.world((297, 210)))
        self.m.dxf.extmin = (*self.world((10, 10)), 0)
        self.m.dxf.extmax = (*self.world((584, 410)), 0)
        self.m.dxf.limmin = self.world((0, 0))
        self.m.dxf.limmax = self.world((594, 420))
        lay = d.layout()
        lay.page_setup(size=(594, 420), margins=(0, 0, 0, 0), units="mm", scale=(1, 1), name="ISO_A2")
        vp = lay.add_viewport(
            center=(297, 210),
            size=(593, 419),
            view_center_point=self.world((297, 210)),
            view_height=419 * s,
            dxfattribs={"layer": "VIEWPORT"},
        )
        vp.dxf.flags = vp.dxf.flags | 16384
        d.layouts.rename(lay.name, self.code + "-A2")
        d.saveas(self.file)
        return self

    def frame(self, caption):
        s = self
        title = self.title
        num = self.no
        en = ["WIRELESS SITE LAYOUT", "TOWER EQUIPMENT LAYOUT", "TOWER ELEVATIONS"][num - 1]
        s.rect(10, 10, 574, 400, "TITLE")
        s.line((10, 388), (584, 388), "FRAME")
        s.line((10, 39), (584, 39), "FRAME")
        s.line((39, 388), (39, 410), "FRAME")
        s.text(24.5, 399, f"{num:02d}", 8.6, "INSET", "c", True)
        s.text(47, 399, title, 7.15, "LABEL", "l", True)
        s.text(50 + width(title, 7.15, True) + 6, 398.3, en, 4.22, "NOTE", "l", True)
        s.text(574, 399, caption, 4.05, "NOTE", "r")
        # Drawing title, status and printing data
        for x in [220, 303, 406, 464, 510, 548]:
            s.line((x, 10), (x, 39), "FRAME")
        s.line((10, 24.5), (220, 24.5), "GRID")
        s.text(
            17,
            31.8,
            [
                "原点 O 为塔心参考点。E 向东，N 向北。尺寸以图注为准。",
                "平面按高度分组投影。箭头指示朝向，两个原点均对应站区 O 点。",
                "H 为设备参考点至地坪的高度。两个视图按相同设备编号对应。",
            ][num - 1],
            3.97,
            "LABEL",
            "l",
            True,
        )
        note = {
            "synthetic": "合成样例 · 无实测数据",
            "photo": "照片估计 · 设备候选与几何待复核",
            "reviewed-model": "复核模型 · 尺度及北向待独立校准",
        }.get(self.site["source"], "输入几何 · 待复核")
        s.text(17, 17.4, note + "    /    仅供资产核对，不用于施工、验收或结构验算。", 3.65, "CHECK")
        for a, b, tag, val, ht in [
            (220, 303, "站点   /   SITE", self.site["name"], 6.9),
            (303, 406, "图号   /   DRAWING NO.", f"SC-{num:02d}", 6.9),
            (406, 464, "图幅与比例   /   SCALE", f"A2    1:{int(s.sc)}", 4.98),
            (464, 510, "图面单位   /   UNIT", "mm", 5.4),
            (510, 548, "版本   /   REV.", self.site["revision"], 5.3),
            (548, 584, "日期   /   DATE", self.site["date"], 4.08),
        ]:
            s.text((a + b) / 2, 31.4, tag, 3.04, "NOTE", "c")
            s.text((a + b) / 2, 19.5, val, min(ht, (b - a - 5) / width(val, 1, True)), "LABEL", "c", True)

    def projected_dim(self, a, b, axis, base, layer, prefix="", height=2.67):
        """Use physical witness points even when they are not collinear with the dimension."""
        u = unit(F(axis))
        if u[0] < -1.0e-7 or (abs(u[0]) < 1.0e-7 and u[1] < 0):
            u = -u
        if (F(b) - a) @ u < 0:
            a, b = b, a
        dim = self.m.add_linear_dim(
            base=self.world(base),
            p1=self.world(a),
            p2=self.world(b),
            angle=math.degrees(math.atan2(u[1], u[0])),
            dimstyle="SITE-MM",
            override={
                "dimtxt": height,
                "dimtsz": 0.8,
                "dimgap": 0.68,
                "dimexo": 0.63,
                "dimexe": 1.35,
                "dimtix": 1,
                "dimpost": prefix + "<>",
            },
            dxfattribs={"layer": layer},
        )
        dim.render()
        measured = dim.dimension.get_measurement()
        require(abs(measured - abs((F(b) - a) @ u) * self.sc) < 0.001, "site dimension")
        self.dims.append(round(measured, 4))
        return dim.dimension

    def align_dim(self, a, b, d, small=False, text_dx=0):
        a, b = F(a), F(b)
        if b[0] < a[0] - 0.000001:
            a, b = b, a
            d = -d
        dim = self.m.add_aligned_dim(
            self.world(a),
            self.world(b),
            distance=d * self.sc,
            dimstyle="SITE-MM",
            dxfattribs={"layer": "DIM"},
            override={"dimtxt": 2.60, "dimgap": 0.9, "dimtsz": 0.9} if small else None,
        )
        if text_dx:
            dim.shift_text(text_dx * self.sc, 0)
        dim.render()
        require(
            abs(float(dim.dimension.get_measurement()) - length(a - b) * self.sc) < 1e-4,
            "aligned dimension",
        )
        self.dims.append(round(dim.dimension.get_measurement(), 4))

    def bar(self, p, step_m, marks=4):
        x, y = p
        w = step_m * 1000 / self.sc
        for i in range(marks):
            self.rect(x + w * i, y, w, 2.4, "POST")
            if i % 2 == 0:
                for yy in np.arange(0.36, 2.28, 0.34):
                    self.line((x + i * w, y + yy), (x + (i + 1) * w, y + yy), "POST")
        for i in (0, 1, marks // 2, marks):
            self.text(
                x + w * i, y + 6.6, f"{i * step_m:g}" + (" m" if i == marks else ""), 3.35, "NOTE", "c"
            )

    def compass(self, x, y, size=1.0):
        c = P(x, y)
        u = size
        self.circ(c, 8 * u, "GRID")
        self.line(c - P(0, 10 * u), c + P(0, 13 * u), "BEARING")
        self.line(c - P(9 * u, 0), c + P(9 * u, 0), "GRID")
        self.poly([c + P(-4 * u, -5 * u), c + P(0, 13 * u), c + P(4 * u, -5 * u), c], "BEARING", True)
        for t in np.arange(0.4, 4, 0.34):
            self.line(c + P(-t, -1.25 * t), c + P(-t, 13 * u - t * 4.5), "BEARING")
        self.text(x, y + 17.6 * u, "N", 4.67, "INSET", "c", True)

    def subtitle(self, x, y, t, w, extra="", h=4.46):
        self.text(x, y, t, h, "LABEL", "l", True)
        if extra:
            self.text(x + w, y, extra, 3.35, "NOTE", "r")
        self.line((x, y - 6), (x + w, y - 6), "FRAME")

    def table(
        self, x, yt, widths, head, rows, h=9.6, fs=3.56, cell=None, left=(), colored=True, inner=True
    ):
        xx = x + np.cumsum([0] + widths)
        r = len(rows)
        require(len(head) == len(widths), "table columns")
        self.line((xx[0], yt), (xx[-1], yt), "GRID")
        if inner:
            for xi in xx[1:-1]:
                self.line((xi, yt), (xi, yt - h * (r + 1)), "GRID")
        for j, row in enumerate([head] + rows):
            require(len(row) == len(head), "table row")
            yc = yt - (j + 0.5) * h
            self.line((xx[0], yc - h / 2), (xx[-1], yc - h / 2), "FRAME" if j == 0 else "GRID")
            for i, t in enumerate(row):
                align = "l" if i in left else "c"
                position = xx[i] + 2.7 if i in left else (xx[i] + xx[i + 1]) / 2
                ly = "NOTE" if j == 0 else ("LABEL" if cell is None else cell(j - 1, i))
                b = j == 0 or (colored and i == 0)
                th = fs - 0.2 if j == 0 else fs
                th = min(th, th * (widths[i] - 3.2) / max(0.01, width(str(t), th, b)))
                self.text(position, yc, str(t), th, ly, align, b)

    def bubble(self, p, label, r=3.8, ly="INSET", font=3.75):
        self.circ(p, r, ly)
        self.text(*p, label, font, ly, "c", True)

    def view_mark(self, c, direction, tag):
        v = unit(direction)
        d = F(c)
        self.bubble(d, tag, 4.1, "POST", 3.85)
        self.arrow(d + v * 4.1, d + v * 17, "POST", 2.55)

    def leader(self, pt, elbow, end, primary, second="", ly="LABEL"):
        p, q = F(elbow), F(end)
        right = q[0] > p[0]
        self.poly([pt, p, q], "LEADER")
        self.dot(pt, 0.56, ly)
        t = p[0] + (1.7 if right else -1.7)
        al = "l" if right else "r"
        self.text(t, p[1] + 3.7, primary, 3.95, ly, al, True)
        if second:
            self.text(t, p[1] - 3.7, second, 3.46, "NOTE", al)


def validate_and_plot(sheets, out, pdf_name="SiteCAD.pdf"):
    cv = canvas.Canvas(str(out / pdf_name), pagesize=(594 * mm, 420 * mm), pageCompression=1)
    cv.setTitle("无线站点及铁塔现状图")
    cv.setAuthor("SiteCAD")
    stats = []
    for s in sheets:
        d = ezdxf.readfile(s.file)
        au = d.audit()
        require(not au.errors and not au.fixes, "DXF audit")
        m = d.modelspace()
        require(d.units == units.MM and not m.query("IMAGE"), "model units")
        ims = {ent.dxf.name: ent for ent in m.query("INSERT")}
        require(set(ims) == set(s.expected) and len(ims) == len(m.query("INSERT")), "block list")
        for key, (c, attrs) in s.expected.items():
            ent = ims[key]
            require(length(F(ent.dxf.insert)[:2] - F(c)) < 0.0001, key)
            require(attrs == {a.dxf.tag: a.dxf.text for a in ent.attribs}, key)
        require(s.dims == [round(a.get_measurement(), 4) for a in m.query("DIMENSION")], "dimension values")
        stats.append(
            [
                s.code,
                s.file.name,
                len(m),
                len(m.query("TEXT")),
                len(ims),
                len(m.query("DIMENSION")),
                len(au.errors),
                len(au.fixes),
            ]
        )
        cv.bookmarkPage(s.code)
        cv.addOutlineEntry(s.code + "    " + s.title, s.code, level=0)
        cv.saveState()
        cv.scale(mm, mm)
        cv.setLineCap(1)
        cv.setLineJoin(1)
        txtboxes = []

        def draw_entity(ent, deflayer="LABEL"):
            name = ent.dxftype()
            layer = ent.dxf.get("layer", "0")
            if layer == "0":
                layer = deflayer
            if layer in ("Defpoints", "DATA", "VIEWPORT"):
                return
            require(layer in L, layer)
            if name in ("INSERT", "DIMENSION"):
                for el in ent.virtual_entities():
                    draw_entity(el, layer)
                return
            colour = HexColor("#" + L[layer][1])
            cv.setStrokeColor(colour)
            cv.setFillColor(colour)
            cv.setLineWidth(L[layer][2])
            if name == "LINE":
                cv.line(*s.paper(ent.dxf.start), *s.paper(ent.dxf.end))
            elif name == "LWPOLYLINE":
                arr = [s.paper(p) for p in ent.get_points("xy")]
                p = cv.beginPath()
                p.moveTo(*arr[0])
                for a in arr[1:]:
                    p.lineTo(*a)
                if ent.closed:
                    p.close()
                cv.drawPath(p, stroke=1, fill=0)
            elif name == "CIRCLE":
                cv.circle(*s.paper(ent.dxf.center), ent.dxf.radius / s.sc, fill=0)
            elif name in ["MTEXT", "TEXT"]:
                if name == "TEXT":
                    al, ins, _ = ent.get_placement()
                    align = {TA.MIDDLE_LEFT: "l", TA.MIDDLE_CENTER: "c", TA.MIDDLE_RIGHT: "r"}[al]
                    h = ent.dxf.height / s.sc / 0.765
                    ta = ent.dxf.rotation
                    t = ent.dxf.text
                else:
                    align = "c"
                    ins = ent.dxf.insert
                    h = ent.dxf.char_height / s.sc / 0.765
                    ta = ent.get_rotation()
                    t = ent.plain_text()
                bold = ent.dxf.style == "CNB"
                x, y = s.paper(ins)
                wp = width(t, h, bold)
                xoff = {"l": 0, "r": -wp, "c": -wp / 2}[align]
                cv.saveState()
                cv.translate(x, y)
                if ta:
                    cv.rotate(ta)
                cv.setFont(fonts[int(bold)], h)
                cv.drawString(xoff, -0.363 * h, t)
                cv.restoreState()
                # Screen overlapping labels and overflows to guide the final plot check.
                aa = math.radians(ta)
                right = P(math.cos(aa), math.sin(aa))
                up = perp(right)
                pts = F(
                    [
                        P(x, y) + right * dx + up * dy
                        for dx in (xoff, xoff + wp)
                        for dy in (-0.43 * h, 0.46 * h)
                    ]
                )
                lower = pts.min(0)
                upper = pts.max(0)
                if (lower < F([9.95, 9.95])).any() or (upper > F([584.05, 410.05])).any():
                    s.labels.append("Outside frame: " + t)
                for low, high, other in txtboxes:
                    a = np.minimum(upper, high) - np.maximum(lower, low)
                    if min(a) > 0.12:
                        s.labels.append("Inspect labels: " + t + " / " + other)
                txtboxes.append((lower, upper, t))
            else:
                raise ValueError((layer, name))

        for ent in m:
            draw_entity(ent)
        cv.restoreState()
        cv.showPage()
        print("Checked", s.file.name, len(txtboxes), "labels", flush=True)
    cv.save()
    return stats
