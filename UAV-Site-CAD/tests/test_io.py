import hashlib
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from sitecad.cli import main
from sitecad.gui import command
from sitecad.photos import (
    SurveyError,
    gps_position,
    inventory,
    local_enu,
    prepare_images,
    xmp_numbers,
)
from sitecad.reviewed import check_photos
from sitecad.sfm import image_pairs


def test_photos_deduplicate_without_leaking_position(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    a = raw / "image.jpg"
    Image.new("RGB", (96, 64), "white").save(a)
    with a.open("ab") as f:
        f.write(
            b'drone-dji:GpsLatitude="45" drone-dji:GpsLongitude="15" drone-dji:AbsoluteAltitude="+48.125"'
        )
    (raw / "copy.jpg").write_bytes(a.read_bytes())
    (raw / "bad.png").write_bytes(b"not a photograph")
    frames, skips = inventory(raw)
    assert len(frames) == 1 and len(skips) == 2
    assert frames[0].gps is None and frames[0].enu is not None
    assert not ({"gps", "longitude", "latitude", "enu"} & frames[0].public().keys())
    prepare_images(raw, frames, tmp_path / "images", 64)
    f = tmp_path / "images/P0001.jpg"
    with Image.open(f) as im:
        assert max(im.size) == 64 and not im.getexif()
    assert b"drone-dji" not in f.read_bytes()


def test_coordinates_and_invalid_height():
    xmp = xmp_numbers(
        b'<drone-dji:GpsLongtitude="50.1" drone-dji:GpsLatitude="-4.1" drone-dji:RelativeAltitude="5"/>'
    )
    assert gps_position(xmp, {}) is None
    assert gps_position({**xmp, "AbsoluteAltitude": 35.0}, {}) == (-4.1, 50.1, 35.0)
    assert gps_position({}, {1: "S", 2: [1, 30, 0], 3: "E", 4: [1, 15, 0], 5: 1, 6: 2}) == (
        -1.5,
        1.25,
        -2.0,
    )
    enu = local_enu([(0.0, 1.0, 0.0), (0.0, 1.001, 15.0)])
    np.testing.assert_allclose(enu[1], [111.3195, 0, 15], atol=0.01)


def test_pairing_is_limited_and_unique():
    frames = [SimpleNamespace(enu=np.array([i % 10, 0, i // 10]), yaw=30) for i in range(60)]
    pairs = image_pairs(frames)
    assert all(i < j for i, j in pairs)
    assert len(pairs) == len(set(pairs)) < len(frames) * 15
    assert len(image_pairs(frames, exhaustive=True)) == 60 * 59 // 2


def test_refuse_foreign_ledger(tmp_path):
    ledger = tmp_path / "Data"
    ledger.mkdir()
    digest = hashlib.sha256(b"test").hexdigest()
    (ledger / "input_hashes.csv").write_text(
        "编号,相对路径,SHA256\nP001,imgs/test.jpg," + digest + "\n", encoding="utf-8"
    )
    assert check_photos([SimpleNamespace(id="P0001", sha256=digest)], tmp_path) == {"P001": "P0001"}
    with pytest.raises(SurveyError, match="disagree"):
        check_photos([SimpleNamespace(id="P0001", sha256="0" * 64)], tmp_path)


def test_preflight_keeps_inputs(tmp_path, monkeypatch):
    sentinel = tmp_path / "survey.jpg"
    sentinel.write_bytes(b"preserved")
    monkeypatch.chdir(tmp_path)
    assert main(["run", str(tmp_path), "--out", str(tmp_path / "bad")]) == 2
    assert main(["demo", "--out", str(tmp_path)]) == 2
    assert main(["demo", "--out", str(tmp_path / "demo"), "--dwg", "required", "--oda", "/notthere"]) == 2
    assert not (tmp_path / "demo").exists()
    assert sentinel.read_bytes() == b"preserved"


def test_gui_paths_are_separate_argv(tmp_path):
    p = str(tmp_path / "包含 空格")
    cmd = command(1, p, str(tmp_path / "destination"), "Tower 1", p)
    assert cmd[0] == "run" and cmd[1] == p and cmd[cmd.index("--station") + 1] == "Tower 1"
    assert cmd[cmd.index("--reviewed") + 1] == p
    with pytest.raises(ValueError):
        command(0, "", p, "X")
