"""Numerical tests use generated points, never field captures."""

import numpy as np
import pytest

from sitecad.compact import intersections
from sitecad.demo import synthetic
from sitecad.drawings import tiers
from sitecad.geometry import unit
from sitecad.infer import fence_candidate, fit_legs, support_proposals
from sitecad.panels import solve_face
from sitecad.scene import compass, sector
from sitecad.stereo import choose_pairs


@pytest.mark.parametrize("n", [3, 4])
def test_recovers_regular_legs_from_independent_samples(n):
    rng = np.random.default_rng(44)
    z = np.linspace(1.0, 26.0, 1300)
    bases = np.array([compass(i * 360 / n + 17) for i in range(n)]) * 1.9
    sample = []
    for xy in bases:
        path = xy * (1 - 0.015 * z.reshape(-1, 1))
        sample.extend(np.column_stack([path, z]) + rng.normal(0, 0.018, (len(z), 3)))
    sample.extend(rng.uniform([-2, -2, 2], [2, 2, 20], (550, 3)))
    legs = fit_legs(np.array(sample), 30)
    assert len(legs) == n
    for _, base in legs:
        assert min(np.linalg.norm(bases - base, axis=1)) < 0.06
    assert fit_legs(np.empty((0, 3)), 30) == []


def test_fence_requires_all_four_edges():
    rng = np.random.default_rng(7)
    pts = []
    for x in (-4.3, 4.3):
        u = rng.uniform(-4.3, 4.3, 950)
        v = np.full(len(u), x)
        z = rng.uniform(1.65, 2.2, len(u))
        pts.extend([np.column_stack([u, v, z]), np.column_stack([v, u, z])])
    good = np.concatenate(pts)
    outline = np.array(fence_candidate(good))
    assert outline.shape == (4, 2)
    np.testing.assert_allclose(np.ptp(outline, axis=0), [8.6, 8.6], atol=0.22)
    assert fence_candidate(np.concatenate(pts[:2])) == []


def test_vertical_support_needs_repeatable_surface():
    rng = np.random.default_rng(122)
    d = dict(id="TEST", kind="panel", azimuth_deg=0, center=[0, 1, 15], height_m=2, status="candidate")
    assert support_proposals(np.empty((0, 3)), [d]) == [] and "support" not in d
    h = np.linspace(13.8, 16.2, 1200)
    pts = np.column_stack([np.zeros(len(h)), np.full(len(h), 0.68), h]) + rng.normal(0, 0.02, (len(h), 3))
    answer = support_proposals(pts, [d])
    assert len(answer) == 1 and answer[0]["id"] == d["support"]
    assert d["support_status"] == "candidate"


def test_panel_rays_and_height_split():
    # World front faces south. Image corners are TL, TR, BR, BL.
    corners = np.array([[-0.2, 0, 12], [0.2, 0, 12], [0.2, 0, 10], [-0.2, 0, 10]])
    eyes = np.array([[x, -6.0, 12.0] for x in [-4.0, -2.0, 0.0, 2.0, 4.0]])
    rays = np.array([[unit(c - e) for c in corners] for e in eyes])
    d = solve_face(eyes, rays, np.array(list("ABCDE")))
    assert d["status"] == "candidate" and d["height_m"] == pytest.approx(2)
    assert d["azimuth_deg"] == pytest.approx(180.0)
    assert d["tilt_deg"] == pytest.approx(0.0, abs=1e-6)
    assert d["electrical_deg"] is None
    assert sector(359) == "A" and sector(93) == "B" and sector(249) == "C"
    split, z = tiers(synthetic())
    assert len(split[0]) == len(split[1]) == 6 and z[0] > z[1]


def test_no_candidate_from_parallel_rays():
    origins = np.array([[0.0, 0.0, 0.0], [0.3, 0.0, 0.0], [0.5, 0.0, 0.0]])
    rays = np.tile([0, 0, 1.0], (3, 1))
    result = intersections(origins, rays, np.ones(3), 30)
    assert not len(result)
    assert choose_pairs({"only": (np.array([1.0, 0.0, 0.0]), np.eye(3))}) == []
