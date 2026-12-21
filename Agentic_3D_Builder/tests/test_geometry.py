from collections import Counter
import numpy as np
import pytest

from agentic3d.common import frame, orientation, sector
from agentic3d.demo import sample_plan, brace
from agentic3d.geometry import make_one
from agentic3d.scene import analyze, prepare
from agentic3d.viewer import triangulate


@pytest.mark.parametrize(
    "deg,expected",
    [
        (0, "A"),
        (60.49, "A"),
        (60.5, "B"),
        (180.49, "B"),
        (180.5, "C"),
        (300.49, "C"),
        (300.5, "A"),
        (359.5, "A"),
        (-0.6, "A"),
        (None, None),
    ],
)
def test_sectors(deg, expected):
    assert sector(deg) == expected


def test_orientation_and_missing_north():
    n = [0, 1, -1]
    assert orientation(n, 10) == {
        "azimuth_true_deg": 350.0,
        "mechanical_down_deg": 45.0,
        "sector": "A",
    }
    assert orientation([1, 0, 0], 0)["azimuth_true_deg"] == 90
    assert orientation([0, 0, 1], 0)["sector"] is None
    pose = orientation(n, None)
    assert pose["mechanical_down_deg"] == 45 and pose["sector"] is None
    for direction in (n, [1, 0, 0], [0, 0, 1]):
        R = frame(direction)
        np.testing.assert_allclose(R.T @ R, np.eye(3), atol=1e-10)
        assert np.linalg.det(R) == pytest.approx(1)
    with pytest.raises(ValueError, match="Zero"):
        orientation([0, 0, 0], 0)


@pytest.mark.parametrize("tag", ["pipe", "sweep", "angle"])
def test_closed_shapes(tag):
    t = dict(tag=tag, c=[0, 0, 0], h=1.0, r=0.03, k=14, B=np.eye(3), g=0.004)
    if tag == "sweep":
        t["xyz"] = [[0, 0, 0], [0, 0, 1], [1, 0, 1]]
    if tag == "angle":
        t = brace(np.zeros(3), np.array([0.0, 1.0, 1.0]))
    points, faces, _ = make_one(t)
    triangles = [q for f in faces for q in triangulate(points, f)]
    edges = Counter((x, y) for q in triangles for x, y in zip(q, q[1:] + q[:1]))
    assert all(k == 1 and edges[b, a] == 1 for (a, b), k in edges.items())
    xyz = points[np.asarray(triangles)]
    assert (
        np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1).min() > 1e-12
    )


@pytest.mark.parametrize(
    "path",
    [
        [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]],
        [[0.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 0.0, 0.0]],
        [[0.0, 0.0, 0.0], [np.nan, 0.0, 0.0]],
    ],
)
def test_invalid_sweeps(path):
    with pytest.raises(ValueError):
        make_one({"tag": "sweep", "r": 0.01, "k": 10, "xyz": path})


def test_invalid_pipe_wall():
    with pytest.raises(ValueError, match="wall"):
        make_one({"tag": "pipe", "r": 0.05, "g": 0.05, "k": 12})


@pytest.mark.parametrize(
    "change,match",
    [
        ({"support": "MISSING"}, "Unresolved support"),
        ({"support": "LEG-1"}, "cycle"),
        ({"evidence": ""}, "evidence"),
        ({"assumed": "unknown"}, "assumption"),
        ({"id": "LEG-1"}, "duplicate"),
        ({"R": np.diag([-1, 1, 1])}, "right-handed"),
    ],
)
def test_bad_records(change, match):
    p = sample_plan()
    p["objects"][0].update(change)
    with pytest.raises(ValueError, match=match):
        prepare(p)


def test_recompute_from_solid():
    p = prepare(sample_plan())
    panel = next(q for q in p["objects"] if q.get("role") == "antenna")
    panel["size"][2] += 0.04
    with pytest.raises(ValueError, match="disagrees"):
        analyze(p)


def test_disk_depth_position():
    p = sample_plan()
    panel = next(q for q in p["objects"] if q.get("role") == "antenna")
    panel["shape"] = "disk"
    panel["size"] = [0.4, 0.4, 0.1]
    R = np.asarray(panel["R"])[:, [2, 0, 1]]
    panel["solids"] = [dict(tag="round", k=48, r=0.2, c=panel["center"], B=R, h=0.1, m="white")]
    m = analyze(prepare(p))["measurements"][panel["id"]]
    np.testing.assert_allclose(m["size_m"], [0.4, 0.1, 0.4], atol=1e-9)


def test_missing_cable_ends_are_not_invented():
    p = sample_plan()
    wire = p["objects"][-1]
    wire["near_end"] = "unresolved"
    wire.pop("other_end")
    assert prepare(p)["objects"][-1]["other_end"] == "unresolved"
    wire["other_end"] = "unobserved-device"
    with pytest.raises(ValueError, match="far endpoint"):
        prepare(p)
