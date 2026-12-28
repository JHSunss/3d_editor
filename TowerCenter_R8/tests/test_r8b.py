"""No site photos, cached contours or experimental annotations are needed."""
from pathlib import Path
import sys
import unittest
import math

import cv2 as cv
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from consensus8 import prepare, confirm, reconcile, revise
from center8 import shortlist
from twist8 import rotation, corrections, degrees

cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)


def fixture(n, rise, shift, relight=False):
    """Two textured planes and a regular polygon with internal braces."""
    width, height = 1920, 1080
    pp = np.array([960., 540.])
    focal, distance = 1340., 11.
    target = np.array([1.35, -.90])
    center = pp + focal * target / distance
    theta = .31 + 2 * np.pi * np.arange(n) / n
    unit = np.column_stack((np.cos(theta), np.sin(theta)))
    rng = np.random.default_rng(62870 + n)
    small = rng.integers(25, 203, (150, 265, 3), dtype=np.uint8)
    bg = cv.resize(small, (width, height), interpolation=cv.INTER_CUBIC)
    fg = np.zeros_like(bg)
    mask = np.zeros((height, width), np.uint8)
    prev = None
    for i, radius in enumerate([149, 126, 104, 84, 65, 47, 31]):
        vertices = np.int32(np.rint(center + radius * unit))
        size = 14 if i == 0 else 5
        color = (225 - 10*i, 227 - 10*i, 237 - 10*i)
        for image, value in [(mask, 255), (fg, color)]:
            cv.polylines(image, [vertices], True, value, size, cv.LINE_AA)
            if prev is not None:
                for j in range(n):
                    cv.line(image, prev[j], vertices[j], value, 5, cv.LINE_AA)
                    cv.line(image, prev[j], vertices[(j+1) % n], value, 3, cv.LINE_AA)
        if i == 0:
            cv.polylines(fg, [vertices], True, (40, 70, 205), 5, cv.LINE_AA)
        prev = vertices

    def upper(im, z):
        scale = z / (z + rise)
        trans = (1 - scale) * pp - focal * np.array(shift) / (z + rise)
        return cv.warpAffine(im, np.column_stack([np.eye(2)*scale, trans]),
                             (width, height), borderMode=cv.BORDER_REFLECT_101)

    lower = np.where(mask[:, :, None] > 120, fg, bg)
    second = np.where(upper(mask, distance)[:, :, None] > 120,
                      upper(fg, distance), upper(bg, 40.))
    if relight:
        second = cv.convertScaleAbs(second, alpha=.86, beta=5.)
    return (lower, second, pp, focal, rise), target


def descriptor(rank, origin, rho, primary=True, offset=0.):
    """Measurement-only fixture for a possible conflict in the inferred scale."""
    return dict(
        rank=rank, source_ok=True, other_ok=True,
        own=0. if primary else .5, opp=.03, both_m=.02, boundary=.6,
        n=4, origin=origin, rho=rho, theta=.25, width=1.,
        x=offset, y=0., low_margin=.45, anchor_m=.01, any_m=.01,
        two=True, mates=2, other_any=.01, other_m=.02, corr=.7, votes=2,
    )


class TestR8B(unittest.TestCase):
    def test_two_views_from_pixels(self):
        for n, dz, shift, relight in [
            (3, 2., (.12, -.09), False), (4, 2., (-.24, .18), True),
            (3, 5., (-.09, -.12), False), (4, 5., (0., 0.), True),
        ]:
            with self.subTest(n=n, dz=dz):
                images, target = fixture(n, dz, shift, relight)
                options = prepare(*images)
                self.assertIn(len(options), range(1, 5))
                for j, item in enumerate(options, 1):
                    self.assertEqual(item["box"]["n"], n)
                    position = confirm(options, j)
                    self.assertLess(math.dist(position["first"], target), .10)
                    self.assertLess(math.dist(position["upper"], target - shift), .10)

    def test_one_peak_cannot_override_agreement(self):
        inputs = [descriptor(1, 0, 3.), descriptor(2, 2, 3.01, offset=.01),
                  descriptor(3, 0, 4.3, False, .78)]
        self.assertEqual([s["rank"] for s in shortlist(inputs)], [3])
        visible, evidence = revise(inputs)
        self.assertEqual(evidence["votes"], [1, 2])
        self.assertEqual(evidence["removed"], [3])
        self.assertTrue(visible)
        self.assertTrue(all(s["rank"] in (1, 2) for s in visible))

    def test_ambiguous_or_same_view_cannot_trigger_the_repair(self):
        low = descriptor(1, 0, 3.)
        high = descriptor(2, 2, 3.01)
        peak = descriptor(3, 0, 4.3, False, .78)
        for records in [
            [low, dict(high, origin=0), peak],
            [low, dict(high, n=3), peak],
            [low, dict(high, x=.25), peak],
            [low, dict(high, source_ok=False), peak],
            [low, high, peak, descriptor(4, 2, 4.3, False, .79)],
        ]:
            with self.subTest(records=records):
                revised, evidence = reconcile(records)
                self.assertIsNone(evidence)
                self.assertEqual(revised, records)

    def test_display_number_and_skip(self):
        accepted = dict(accepted=True, ex=.6, ey=.4, move_x=.1, move_y=.15, hat_h=10.)
        items = [dict(box=dict(rank=4), result=accepted)]
        self.assertIsNone(confirm(items, 0))
        self.assertEqual(confirm(items, 1)["upper"], [.5, .25])
        self.assertIsNone(confirm([dict(result=dict(accepted=False))], 1))
        with self.assertRaises(ValueError):
            confirm(items, 4)

    def test_blank_images_and_invalid_height(self):
        first = np.zeros((1080, 1920, 3), np.uint8)
        upper = np.full_like(first, 128)
        self.assertEqual(prepare(first, upper, [960., 540.], 1340., 2.), [])
        with self.assertRaises(ValueError):
            prepare(first, upper, [960., 540.], 1340., 0.)

    def test_fixed_camera_bias_under_a_vertical_turn(self):
        bias = rotation([.41, 1.4, 0.])
        for angle in [178., 180., 181.5]:
            turn = rotation([0., 0., angle])
            lo, hi = corrections(bias @ turn @ bias.T)
            self.assertLess(degrees(lo @ bias), 5.e-6)
            self.assertLess(degrees(hi @ bias @ turn), 5.e-6)


if __name__ == "__main__":
    unittest.main()
