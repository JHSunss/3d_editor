import csv
import gzip
import json
from importlib.util import find_spec

import pytest

from agentic3d.cli import main
from agentic3d.common import read_document
from agentic3d.demo import sample_plan
from agentic3d.scene import prepare


def rows(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def test_public_demo_and_roundtrip(tmp_path):
    d = tmp_path / "demo"
    assert main(["demo", "--out", str(d)]) == 0
    audit = read_document(d / "audit.json")
    assert len(rows(d / "inventory.csv")) == audit["objects"] == 52
    assert audit["solids"] == 157
    assert len(rows(d / "equipment.csv")) == 6
    assert {q["other_end"] for q in rows(d / "cables.csv")} == {"unresolved"}
    html = (d / "index.html").read_text(encoding="utf8")
    assert "PANEL-1" in html and "__PAYLOAD__" not in html and "https://" not in html
    with pytest.raises(SystemExit):
        main(["demo", "--out", str(d)])
    gz = tmp_path / "plan.json.gz"
    gz.write_bytes(gzip.compress((d / "scene.json").read_bytes()))
    d2 = tmp_path / "from-gzip"
    assert main(["build", str(gz), "--out", str(d2), "--no-viewer"]) == 0
    assert read_document(d2 / "audit.json") == audit
    assert main(["audit", str(gz)]) == 0


def test_spreadsheet_and_browser_escape(tmp_path):
    p = sample_plan()
    p["objects"][0]["evidence"] = '=1+1</script><script id="probe">'
    path = tmp_path / "review.json"
    path.write_text(json.dumps(p), encoding="utf8")
    out = tmp_path / "out"
    main(["build", str(path), "--out", str(out)])
    assert rows(out / "inventory.csv")[0]["evidence"].startswith("'=")
    assert '<script id="probe">' not in (out / "index.html").read_text(encoding="utf8")


def test_angles_when_north_is_unknown():
    p = sample_plan()
    p["rotation"] = None
    t = next(q for q in prepare(p)["objects"] if q.get("role") == "antenna")
    assert t["azimuth_true_deg"] is None and t["sector"] is None
    assert t["mechanical_down_deg"] == pytest.approx(2.5)


@pytest.mark.bim
def test_optional_blender_ifc(tmp_path):
    if not all(find_spec(package) for package in ("bpy", "ifcopenshell")):
        pytest.skip("Install the bim extra for end-to-end verification")
    out = tmp_path / "metric scene"
    assert main(["demo", "--ifc", "--out", str(out)]) == 0
    assert (out / "model.blend").stat().st_size > 0
    report = read_document(out / "ifc_report.json")
    assert report["products"] == report["geometries"] == 52
    assert not report["diagnostics"] and not report["dimension_flags"]
    check = read_document(out / "blender_check.json")
    assert len(check["measurements"]) == 52
    pairs = {frozenset(p[:2]) for p in check["contacts"]["surface_intersections"]}
    for r in sample_plan()["objects"]:
        if "attachment" in r:
            assert {r["attachment"], r["id"]} in pairs
            assert {r["attachment"], r["support"]} in pairs
    assert check["measurements"]["PANEL-1"]["mechanical_down_deg"] == pytest.approx(6.0, abs=0.002)
