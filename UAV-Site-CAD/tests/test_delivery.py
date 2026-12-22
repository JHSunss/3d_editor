import csv
import zipfile

import ezdxf
import numpy as np
import pytest
from pypdf import PdfReader

from sitecad.cli import main
from sitecad.delivery import deliver, oda_path
from sitecad.demo import synthetic
from sitecad.photos import SurveyError
from sitecad.scene import load_json, validate


def test_three_editable_sheets(tmp_path):
    out = tmp_path / "demo"
    site = synthetic()
    report = deliver(site, out, "off")
    assert not report["dwg_round_trip"] and not (out / "DWG").exists()
    assert all(not r["labels_to_review"] for r in report["sheets"])
    assert report["device_count"] == 12
    drawings = sorted((out / "DXF").glob("*.dxf"))
    assert len(drawings) == 3
    for j, file in enumerate(drawings):
        doc = ezdxf.readfile(file)
        assert not doc.audit().errors and doc.units == 4
        model = doc.modelspace()
        assert len(model.query("DIMENSION")) > 0
        assert len(model.query("TEXT")) >= 50
        assert not model.query("IMAGE")
        if j > 0:
            block = model.query("INSERT")[0]
            assert block.get_attrib_text("SITE_ID") == "DEMO-01"
            assert block.get_attrib_text("ELEC_DEG") == ""
    with (out / "equipment.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 12 and len({r["id"] for r in rows}) == 12
    pdf = PdfReader(out / "SiteCAD.pdf")
    assert len(pdf.pages) == 3
    for i, page in enumerate(pdf.pages):
        assert f"SC-0{i + 1}" in page.extract_text()
        np.testing.assert_allclose(
            [page.mediabox.width * 25.4 / 72, page.mediabox.height * 25.4 / 72], [594, 420], atol=0.002
        )
    with zipfile.ZipFile(out / "SiteCAD.zip") as z:
        assert len(z.namelist()) == 7 and z.testzip() is None
        assert not any(n.endswith((".jpg", ".png", ".db", ".exe")) for n in z.namelist())
    # Site JSON can be edited and drawn again, without loading a photo model.
    assert main(["draw", str(out / "site.json"), "--out", str(tmp_path / "again"), "--dwg", "off"]) == 0


def test_reject_duplicate_and_invalid_geometry(tmp_path):
    bad = synthetic()
    bad["devices"][0]["id"] = bad["devices"][1]["id"]
    with pytest.raises(SurveyError, match="Duplicate"):
        deliver(bad, tmp_path / "bad", dwg="off")
    assert not (tmp_path / "bad").exists()
    bad = synthetic()
    bad["devices"][0]["center"][2] = float("nan")
    with pytest.raises(SurveyError):
        validate(bad)
    bad = synthetic()
    bad["devices"][0]["support"] = "MISSING"
    with pytest.raises(SurveyError):
        validate(bad)


def test_missing_evidence_stays_unknown(tmp_path):
    site = synthetic()
    site.update(devices=[], boundary=[], footprints=[], mounts=[], gates=[], routes=[])
    out = tmp_path / "blank"
    result = deliver(site, out, "off")
    assert result["device_count"] == 0
    assert not load_json(out / "site.json")["devices"]
    assert all(not row["labels_to_review"] for row in result["sheets"])


def test_real_converter_if_installed(tmp_path):
    if not oda_path():
        pytest.skip("Optional local ODA File Converter not installed")
    out = tmp_path / "dwg"
    assert deliver(synthetic(), out, "required")["dwg_round_trip"]
    dwg = list((out / "DWG").glob("*.dwg"))
    assert len(dwg) == 3 and all(p.read_bytes().startswith(b"AC1024") for p in dwg)


def test_failed_converter_never_publishes_partial_set(tmp_path, monkeypatch):
    import sitecad.delivery as mod

    monkeypatch.setattr(mod, "oda_path", lambda _: tmp_path)

    def fail(*args):
        raise SurveyError("Failed conversion")

    monkeypatch.setattr(mod, "_convert", fail)
    with pytest.raises(SurveyError, match="Failed conversion"):
        deliver(synthetic(), tmp_path / "partial", "required")
    assert not (tmp_path / "partial").exists()
