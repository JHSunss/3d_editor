import numpy as np
import pytest

from sitecad.geometry import align, project, ray, robust_fit, similarity, triangulate, unit
from sitecad.photos import SurveyError
from sitecad.review import survey_id, write_review
from sitecad.scene import dump_json
from sitecad.survey import read_marks, survey_site


def camera(origin):
    z = unit(np.array([0.0, 0.0, 5.0]) - origin)
    x = unit(np.cross(z, [0.0, 0.0, 1.0]))
    y = np.cross(z, x)
    return dict(
        width=1600,
        height=1400,
        center=list(origin),
        rotation=[x.tolist(), y.tolist(), z.tolist()],
        params=[900.0, 800.0, 700.0, -0.06],
        enu=None,
    )


@pytest.fixture
def cams():
    return {f"P{i:04d}": camera([u, -15.0, 7.0]) for i, u in enumerate((-6.0, 0.0, 6.0))}


def test_robust_similarity_and_reflection_guard():
    rng = np.random.default_rng(100)
    src = rng.normal(size=(24, 3))
    rotation = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    dst = 2 * src @ rotation.T + [8, 9, 7]
    dst[6] += 40
    fit, err, mask = robust_fit(src, dst, 0.2)
    assert fit.scale == pytest.approx(2)
    assert np.linalg.det(fit.rotation) == pytest.approx(1.0)
    assert mask.sum() == 23 and not mask[6] and err[mask].max() < 1e-9


def test_bad_alignment():
    with pytest.raises(SurveyError, match="collinear"):
        similarity([[1, 2, 3], [2, 3, 4], [3, 4, 5]], np.eye(3))
    with pytest.raises(SurveyError, match="Insufficient"):
        robust_fit([[0, 0, 0]], [[1, 1, 1]])


def test_projection_and_click_precision(cams):
    point = np.array([1.5, 1, 8])
    picks = {k: project(c, point) for k, c in cams.items()}
    result, qa = triangulate(cams, picks)
    np.testing.assert_allclose(result, point, atol=1e-7)
    for k, c in cams.items():
        np.testing.assert_allclose(ray(c, picks[k]), unit(point - c["center"]), atol=1e-7)
    assert qa["max_px"] < 0.01
    picks["P0001"] += np.array([0, 55])
    with pytest.raises(SurveyError, match="disagree"):
        triangulate(cams, picks)
    with pytest.raises(SurveyError, match="outside"):
        ray(cams["P0001"], [-1, 0])


def test_low_parallax_and_behind(cams):
    c = cams["P0000"]
    with pytest.raises(SurveyError, match="Parallax"):
        triangulate({"a": c, "b": c}, {"a": [100, 100], "b": [100, 100]})
    assert np.isinf(project(c, np.array(c["center"]) - c["rotation"][2])).all()


def test_survey_binding_and_missing_gnss(cams, tmp_path):
    with pytest.raises(SurveyError, match="GNSS"):
        align(cams, [])
    file = tmp_path / "test.json"
    dump_json(file, {"survey": "another job", "points": []})
    with pytest.raises(SurveyError, match="match"):
        read_marks(file, cams)
    write_review(tmp_path, cams)
    html = (tmp_path / "review.html").read_text("utf8")
    assert survey_id(cams) in html and "/*CAMERA_LIST*/" not in html
    assert "https://" not in html


def test_user_marks_set_metric_geometry_without_gnss(tmp_path, cams):
    dump_json(tmp_path / "cameras.json", cams)
    rng = np.random.default_rng(123)
    xyz = rng.uniform([-2, -2, 0.0], [2, 2, 10.0], (300, 3))
    np.savez(tmp_path / "tracks.npz", xyz=xyz, views=np.full(len(xyz), 3), error=np.ones(len(xyz)))
    features = []

    def mark(kind, point, **kw):
        features.append(
            dict(
                id="M" + str(len(features)),
                kind=kind,
                pixels={k: project(c, point).tolist() for k, c in cams.items()},
                **kw,
            )
        )

    for pt in [[0, 0, 0], [2, 0, 0], [0, 2, 0]]:
        mark("control", pt, xyz=(np.array(pt) * 2 + [7, 4, 3]).tolist())
    mark("ground", [0, 0, 0])
    mark("apex", [0, 0, 10])
    for p in [[-2, -2, 0], [2, -2, 0], [2, 2, 0], [-2, 2, 0]]:
        mark("boundary", p)
    mark("panel-bl", [-0.1, -1, 7], group="ANT-1")
    mark("panel-br", [0.1, -1, 7], group="ANT-1")
    mark("panel-tl", [-0.1, -1, 8], group="ANT-1")
    mark("box", [1, 0, 5])
    path = tmp_path / "marks.json"
    dump_json(path, dict(points=features, survey=survey_id(cams), manual_only=True))
    result = survey_site(tmp_path, "test", path, pairs=0)
    assert result["quality"]["method"] == "supplied-controls"
    assert result["top_m"] == pytest.approx(20.0)
    assert len(result["boundary"]) == 4
    panel = next(d for d in result["devices"] if d["kind"] == "panel")
    assert panel["azimuth_deg"] == pytest.approx(180)
    assert panel["tilt_deg"] == pytest.approx(0, abs=0.0001)
    assert panel["width_m"] == pytest.approx(0.4)
    assert panel["center"][2] == pytest.approx(15.0)
    assert next(d for d in result["devices"] if d["kind"] == "box")["center"][2] == pytest.approx(10.0)
