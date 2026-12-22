from collections import defaultdict

import ezdxf
import numpy as np
import pytest

from sitecad.cad import validate_and_plot
from sitecad.demo import synthetic
from sitecad.drawings import site_plan
from sitecad.photos import SurveyError
from sitecad.scene import empty_site, validate
from sitecad.site_dimensions import (
    extent,
    fence_lines,
    legacy_trays,
    measured_rails,
    perpendicular_gap,
    plan_measurements,
    report,
    tray_metrics,
)
from sitecad.survey import append_marks


def rotate(x, angle):
    t = np.radians(angle)
    return (np.asarray(x) @ [[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]] + [2.4, -1.3]).tolist()


@pytest.mark.parametrize("deg", [0, -28, 39, 93, 179])
def test_slab_sizes_and_fence_distances_are_rotation_invariant(deg):
    fence = rotate([[0, 0], [12, 0], [12, 9], [7, 9], [0, 9]], deg)
    outline = rotate([[1, 2], [5, 2], [5, 3.4], [1, 3.4]], deg)
    for boundary in (fence, fence[::-1]):
        m = plan_measurements(
            dict(boundary=boundary, footprints=[dict(id="A", kind="slab", outline=outline)])
        )
        assert len(m["fences"]) == 4
        row = report(m)["slabs"][0]
        assert [row["length_mm"], row["width_mm"]] == [4000, 1400]
        assert sorted(row["offsets_mm"].values()) == [1000, 2000, 5600, 7000]
        for edge, gap, foot, pt in m["slabs"][0]["distances"]:
            assert np.linalg.norm(pt - foot) == pytest.approx(gap)
            assert abs((pt - foot) @ edge.axis) < 1.0e-6
            assert np.dot(foot - edge.a, edge.normal) == pytest.approx(0, abs=1.0e-6)


def test_opening_is_not_a_fence_and_distant_extension_does_not_count():
    boundary = [[0, 0], [10, 0], [10, 10], [0, 10]]
    edges = fence_lines(boundary, [[[1, 0], [4, 0]]])
    south = edges[0]
    assert south.code == "F1"
    assert perpendicular_gap([[2, 1], [3, 1], [3, 3], [2, 3]], south) is None
    assert perpendicular_gap([[12, 1], [13, 1], [13, 3], [12, 3]], south) is None
    gap, foot, _ = perpendicular_gap([[2, 1], [6, 1], [6, 3], [2, 3]], south)
    assert gap == pytest.approx(1)
    assert 4 <= foot[0] <= 6
    assert perpendicular_gap([[4, 0], [6, 0], [6, 2], [4, 2]], south)[0] == pytest.approx(0)


def test_rails_use_external_profiles_not_axis_spacing_or_rung_length():
    rails = np.array([[[0, 0.20], [2.1, 0.20]], [[2.1, -0.20], [0, -0.20]]])
    profiles = np.array(
        [
            [[0, 0.18], [2.1, 0.18], [2.1, 0.22], [0, 0.22]],
            [[0, -0.18], [2.1, -0.18], [2.1, -0.22], [0, -0.22]],
        ]
    )
    item = measured_rails("TRAY-X", rotate(rails, 33), rotate(profiles, 33))
    r = tray_metrics(item)
    assert r["box"].length == pytest.approx(2.1)
    assert r["box"].width == pytest.approx(0.44)
    assert r["gap"] == pytest.approx(0.40)
    with pytest.raises(SurveyError):
        measured_rails("SKEW", [[[0, 0], [1, 0]], [[1, 1], [1, 0]]], profiles)
    with pytest.raises(SurveyError):
        extent([[0, 0], [1, 1], [2, 2]])


def test_old_flat_routes_preserve_unknown_width():
    rails = [[[0, 0], [3, 0]], [[3, 0.40], [0, 0.40]]]
    assert not legacy_trays(rails)
    routes = rails + [[[x, 0], [x, 0.4]] for x in (0.12, 0.8, 1.9, 2.8)]
    site = empty_site("Test", "synthetic")
    site["routes"] = routes
    row = report(plan_measurements(site))["trays"][0]
    assert row["length_mm"] == 3000 and row["width_mm"] is None
    assert row["rail_spacing_mm"] == 400
    assert legacy_trays([]) == []


def test_marked_geometry_does_not_need_a_model():
    marks = defaultdict(list)
    for kind, coords in (
        ("tray", [[0, 0], [2, 0], [2, 0.35], [0, 0.35]]),
        ("slab", [[1, 0], [4, 0], [4, 1], [1, 1]]),
    ):
        marks[kind] = [
            dict(group=kind, id=kind + str(i), p=np.array([*p, 0.65])) for i, p in enumerate(coords)
        ]
    site = empty_site("Example", "photo")
    append_marks(site, marks, np.array([1.0, 1.0, 0.0]))
    rec = report(plan_measurements(site))
    assert rec["slabs"][0]["length_mm"] == 3000 and rec["slabs"][0]["offsets_mm"] == {}
    assert rec["trays"][0]["width_mm"] == 350 and rec["trays"][0]["rail_spacing_mm"] is None
    marks["tray"].pop()
    with pytest.raises(SurveyError, match="four outside"):
        append_marks(site, marks, np.zeros(3))


def test_sc01_has_native_editable_dimensions_and_verified_text(tmp_path):
    site = validate(synthetic())
    sheet = site_plan(site, tmp_path)
    validate_and_plot([sheet], tmp_path)
    assert not sheet.labels
    d = ezdxf.readfile(sheet.file)
    assert not d.audit().errors
    values = defaultdict(list)
    for dim in d.modelspace().query("DIMENSION"):
        measured = round(dim.get_measurement())
        values[dim.dxf.layer].append(measured)
        text = next(v.plain_text() for v in dim.virtual_entities() if v.dxftype() == "MTEXT")
        assert text.split()[-1] == str(measured)
    assert sorted(values["DIM-TRAY"]) == [450, 2600]
    assert sorted(values["DIM-SLAB"]) == [1600, 5700]
    assert 1200 in values["DIM-FENCE"]
    assert 1600 in values["DIM"]
    assert report(sheet.plan_metrics)["tray_plan_sum_mm"] == 2600
    assert len(report(sheet.plan_metrics)["foundations"]) == 4
