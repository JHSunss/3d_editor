import struct
import numpy as np
import pytest
from PIL import Image
from agentic3d.mesh import patches, read_mesh, refine
from agentic3d.survey import align, inspect_images, photo_info, to_enu
from agentic3d.registration import angle_windows, lift_uv, project_box, solve_pose
from agentic3d.demo import sample_plan


def test_similarity_has_direction_scale_translation():
    points = np.array([[0, 0, 0], [10, 0, 1], [10, 5, 2], [0, 5, 2], [-2, 1, 1]], float)
    ref = points[:, [1, 0, 2]] * [-2, 2, 2] + [4.0, 7.0, -1.0]
    fit = align(list(zip(points, ref)))
    np.testing.assert_allclose(fit["shift_m"], [4, 7, -1], atol=1e-8)
    assert fit["rotation"] == pytest.approx(90)
    assert fit["metres_per_unit"] == pytest.approx(2)
    assert max(fit["residual_m"]) < 1e-8


@pytest.mark.parametrize(
    "pairs", [[], [[[1, 2], [1, 2]]] * 3, [[[0, 0], [0, 0]], [[0, 1], [1, 0]], [[0, 2], [2, 0]]]]
)
def test_degenerate_control(pairs):
    with pytest.raises(ValueError):
        align(pairs)


def test_local_enu_crosses_dateline():
    xyz = to_enu([[0, 179.9999, 0], [0, -179.9999, 1]])
    assert 22 < xyz[1, 0] - xyz[0, 0] < 23
    assert xyz[1, 2] - xyz[0, 2] == pytest.approx(1, abs=0.01)


def test_missing_metadata_is_reported(tmp_path):
    image = tmp_path / "empty.png"
    Image.new("RGB", (20, 20)).save(image)
    info = photo_info(image)
    assert info["exif"] is None and info["xmp"] is None
    assert inspect_images(tmp_path, tmp_path) == {"frames": 1, "gps_xy": 0, "gps_xyz": 0}
    assert not (tmp_path / "camera_enu.csv").exists()


def test_raw_exif_parsing(monkeypatch):
    class Metadata(dict):
        def get_ifd(self, tag):
            assert tag == 34853
            return {1: "S", 2: (1, 30, 0), 3: b"W", 4: (20, 15, 0), 5: b"\x01", 6: 15}

    # Use an in-memory EXIF stub with a real temporary file for the XMP reader.
    with monkeypatch.context() as patch:
        patch.setattr(Image.Image, "getexif", lambda _: Metadata({34853: 1}))
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "stub.png"
            Image.new("RGB", (4, 4)).save(f)
            assert photo_info(f)["exif"] == [-1.5, -20.25, -15.0]


def test_native_ply_and_bad_indices(tmp_path):
    p = tmp_path / "mesh.ply"
    header = b"ply\nformat binary_little_endian 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nelement face 2\nproperty list uchar int vertex_indices\nend_header\n"
    v = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 0.0, 2.0], [0.0, 0.0, 2.0]], dtype="<f4")
    p.write_bytes(header + v.tobytes() + struct.pack("<BiiiBiii", 3, 0, 1, 2, 3, 0, 2, 3))
    data, f = read_mesh(p)
    candidates = patches(data, f, min_faces=2)
    assert len(candidates) == 1 and candidates[0]["area"] == pytest.approx(2)
    fit = refine(data, f, candidates[0], 1)
    assert fit["depth"] is None and fit["median_residual"] < 1e-9
    np.savez(tmp_path / "bad.npz", vertices=v, faces=[[0, 1, 4]])
    with pytest.raises(ValueError):
        read_mesh(tmp_path / "bad.npz")
    p.write_bytes(p.read_bytes()[:-3])
    with pytest.raises(ValueError):
        read_mesh(p)


def test_uv_lifting():
    uv = np.array([[[0, 0], [1, 0], [0, 1]]], float)
    world = np.array([[[0, 0, 2], [4, 0, 2], [0, 4, 2]]], float)
    sel, x = lift_uv([[0.5, 0.25], [0.9, 0.9]], uv, world)
    assert list(sel) == [0]
    np.testing.assert_allclose(x, [[2, 1, 2]])


def test_normal_windows():
    r = next(o for o in sample_plan()["objects"] if o.get("role") == "antenna")
    x, z = np.meshgrid(np.linspace(-0.14, 0.14, 20), np.linspace(-0.75, 0.75, 24))
    p = (
        np.column_stack([x.ravel(), np.full(x.size, 0.07), z.ravel()]) @ np.array(r["R"]).T
        + r["center"]
    )
    result = angle_windows(p, r, 0.0)
    assert len(result) == 6
    assert all(q["mechanical_down_deg"] == pytest.approx(2.5) for q in result)


def test_pnp_with_bad_matches():
    pytest.importorskip("cv2")
    K = np.array([[620.0, 0.0, 320.0], [0.0, 620.0, 240.0], [0.0, 0.0, 1.0]])
    center = np.array([0.2, 0.1, -4.0])
    world = np.random.default_rng(18).uniform(-1, 1, (60, 3))
    q = (world - center) @ K.T
    uv = q[:, :2] / q[:, 2:]
    uv[:8] += 90.0
    fit = solve_pose(world, uv, K, [640, 480])
    np.testing.assert_allclose(fit["center"], center, atol=1e-5)
    assert len(fit["inliers"]) == 52
    assert project_box([[0, 0, -5]], fit, K, [640, 480]) is None
    bounds = project_box(world, fit, K, [640, 480])
    assert 0 <= bounds[0] < bounds[2] < 640 and 0 <= bounds[1] < bounds[3] < 480
