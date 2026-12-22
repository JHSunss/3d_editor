"""Write deliverables in a clean directory and validate the DWG round trip."""

from __future__ import annotations

import csv
import os
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import ezdxf
import numpy as np

from .cad import require, validate_and_plot
from .drawings import plot_set
from .photos import SurveyError
from .scene import device_vertices, dump_json
from .site_dimensions import report


def oda_path(given=None):
    explicit = given or os.environ.get("ODA_FILE_CONVERTER")
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if not path.is_file():
            raise SurveyError("Invalid ODA File Converter executable path")
        return path
    installed = shutil.which("ODAFileConverter")
    if installed and Path(installed).resolve().parent != Path.cwd().resolve():
        return Path(installed).resolve()
    if os.name == "nt":
        home = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
        for path in sorted(home.glob("ODA/ODAFileConverter*/ODAFileConverter.exe"), reverse=True):
            if path.is_file():
                return path
    mac = Path("/Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter")
    return mac if mac.is_file() else None


def _convert(app, src, dst, ext):
    dst.mkdir(parents=True, exist_ok=True)
    source = "dxf" if ext == "dwg" else "dwg"
    args = [
        str(app),
        str(src.resolve()),
        str(dst.resolve()),
        "ACAD2010",
        ext.upper(),
        "0",
        "1",
        "*." + source,
    ]
    opts = {}
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = subprocess.SW_HIDE
        opts.update(startupinfo=si, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        subprocess.run(args, cwd=app.parent, check=True, timeout=180, capture_output=True, **opts)
    except (subprocess.SubprocessError, OSError) as ex:
        raise SurveyError(
            f"ODA {ext.upper()} conversion failed: {type(ex).__name__}. Check the converter and display runtime."
        ) from ex
    files = {p.stem for p in src.glob("*." + source)}
    require(files == {p.stem for p in dst.glob("*." + ext)}, "incomplete ODA output")
    if ext == "dwg":
        for p in dst.glob("*.dwg"):
            with p.open("rb") as fp:
                require(fp.read(6) == b"AC1024" and p.stat().st_size > 500, "not a 2010 DWG")


def _compare(left, right):
    def close(a, b):
        return np.allclose(a, b, rtol=0, atol=1.0e-5)

    require(left.dxftype() == right.dxftype() and left.dxf.layer == right.dxf.layer, "entity type / layer")
    a, b = left.dxf, right.dxf
    ty = left.dxftype()
    if ty == "INSERT":
        require(a.name == b.name and close(a.insert, b.insert), "insert")

        def attrs(ent):
            return {t.dxf.tag: t.dxf.text for t in ent.attribs}

        require(attrs(left) == attrs(right), "attributes")
        for m, n in zip(left.virtual_entities(), right.virtual_entities(), strict=True):
            _compare(m, n)
    elif ty == "LWPOLYLINE":
        require(
            left.closed == right.closed and close(left.get_points("xy"), right.get_points("xy")), "polyline"
        )
    elif ty == "CIRCLE":
        require(close(a.center, b.center) and close(a.radius, b.radius), "circle")
    elif ty == "LINE":
        require(close(a.start, b.start) and close(a.end, b.end), "line")
    elif ty == "TEXT":
        p = left.get_placement()
        q = right.get_placement()
        require(
            p[0] == q[0]
            and close(p[1], q[1])
            and a.text == b.text
            and close(a.height, b.height)
            and a.style == b.style
            and abs((a.rotation - b.rotation + 180) % 360 - 180) < 1.0e-6,
            "text",
        )
    elif ty == "DIMENSION":
        require(
            close(left.get_measurement(), right.get_measurement())
            and close(a.text_midpoint, b.text_midpoint),
            "dimension",
        )
    else:
        raise SurveyError("Unsupported CAD entity: " + ty)


def verify(sheets, site, returned=None):
    report = []
    seen = defaultdict(list)
    expected = {e["id"]: np.array(e["center"]) for e in site["devices"]}
    for sheet in sheets:
        base = ezdxf.readfile(sheet.file)
        doc = ezdxf.readfile(returned / sheet.file.name) if returned else base
        audit = doc.audit()
        require(
            not audit.errors and not audit.fixes and doc.units == 4 and doc.dxfversion == "AC1024",
            "format or audit",
        )
        m = doc.modelspace()
        require(
            not m.query("IMAGE") and not any(b.block.is_xref for b in doc.blocks), "external dependencies"
        )
        layout = doc.layout()
        v = layout.query("VIEWPORT")[-1]
        require(abs(v.dxf.view_height / v.dxf.height - sheet.sc) < 1e-6 and v.dxf.flags & 16384, "viewport")
        require(np.allclose([layout.dxf.paper_width, layout.dxf.paper_height], [594, 420]), "paper size")
        if returned:
            require(len(m) == len(base.modelspace()), "entity count")
            for left, right in zip(base.modelspace(), m, strict=True):
                _compare(left, right)
        for block in m.query("INSERT"):
            asset = block.get_attrib_text("EQUIP_ID")
            if not asset:
                continue
            require(asset in expected, "unknown asset")
            pos = expected[asset] * 1000
            tag = block.get_attrib_text("VIEW")
            seen[asset].append(tag)
            x, y = tuple(block.dxf.insert)[:2]
            if tag in ("UP", "LOW"):
                match = np.allclose(
                    [x - (287 * sheet.sc if tag == "LOW" else 0), y], pos[:2], atol=0.001, rtol=0
                )
            elif tag in ("V1_EZ", "V2_NZ"):
                second = tag == "V2_NZ"
                match = np.allclose(
                    [x - (190 * sheet.sc if second else 0), y],
                    [pos[int(second)], pos[2]],
                    atol=0.001,
                    rtol=0,
                )
            else:
                match = tag == "SIDE"
            require(match, "cross-view coordinates " + asset)
        report.append(
            dict(
                sheet=sheet.code,
                scale=sheet.sc,
                entities=dict(Counter(q.dxftype() for q in m)),
                labels_to_review=sheet.labels,
            )
        )
    for k in expected:
        views = seen[k]
        require(
            views.count("V1_EZ") == views.count("V2_NZ") == 1
            and views.count("UP") + views.count("LOW") == 1,
            k,
        )
    return {
        "dwg_round_trip": returned is not None,
        "device_count": len(expected),
        "device_projections": sum(map(len, seen.values())),
        "sheets": report,
    }


def safe_cell(value):
    """Do not let user-entered source labels become spreadsheet formulae."""
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def write_register(site, out):
    fields = [
        "id",
        "kind",
        "status",
        "support",
        "east_m",
        "north_m",
        "height_m",
        "bottom_m",
        "top_m",
        "azimuth_deg",
        "tilt_deg",
        "electrical_deg",
        "sector",
        "reference",
        "support_status",
        "angle_review",
        "evidence",
    ]
    with (out / "equipment.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        for d in site["devices"]:
            hull = device_vertices(d)
            row = dict(
                d,
                east_m=d["center"][0],
                north_m=d["center"][1],
                height_m=d["center"][2],
                bottom_m=hull[:, 2].min() if len(hull) > 1 else None,
                top_m=hull[:, 2].max() if len(hull) > 1 else None,
                evidence=" ".join(d.get("evidence", [])),
            )
            writer.writerow([safe_cell(row.get(k)) for k in fields])


def deliver(site, out, dwg="auto", oda=None):
    """All-or-nothing release. The private work directory is never packaged."""
    out = Path(out).resolve()
    if out.exists():
        raise SurveyError(f"Output already exists. Select a new path: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    app = None if dwg == "off" else oda_path(oda)
    if not app and dwg == "required":
        raise SurveyError("DWG required. Install ODA File Converter or set --oda.")
    with tempfile.TemporaryDirectory(prefix=".sitecad-", dir=out.parent) as tmp:
        stage = Path(tmp) / "delivery"
        stage.mkdir()
        sheets = plot_set(site, stage)
        validate_and_plot(sheets, stage)
        back = None
        if app:
            back = Path(tmp) / "check"
            _convert(app, stage / "DXF", stage / "DWG", "dwg")
            _convert(app, stage / "DWG", back, "dxf")
        quality = verify(sheets, site, back)
        quality["source"] = site["source"]
        quality["quality"] = site.get("quality", {})
        quality["remarks"] = site.get("notes", [])
        if getattr(sheets[0], "plan_metrics", None):
            quality["site_dimensions"] = report(sheets[0].plan_metrics)
        dump_json(stage / "checks.json", quality)
        dump_json(stage / "site.json", site)
        write_register(site, stage)
        with zipfile.ZipFile(stage / "SiteCAD.zip", "x", zipfile.ZIP_DEFLATED) as arc:
            for file in sorted(stage.rglob("*")):
                if file.is_file() and file.suffix in {".pdf", ".dxf", ".dwg", ".csv", ".json"}:
                    arc.write(file, file.relative_to(stage))
        with zipfile.ZipFile(stage / "SiteCAD.zip") as arc:
            require(arc.testzip() is None, "zip failed")
        stage.rename(out)
    print(f"Delivered {'DWG + ' if app else ''}DXF, PDF, CSV and checks to {out}")
    if not app:
        print("No DWG requested or converter not found. No DWG generated.")
    if any(rec["labels_to_review"] for rec in quality["sheets"]):
        print("Review annotation spacing listed in checks.json.")
    return quality
