"""Deterministic image-only checks for the R6 release. No site files required."""
import math
from pathlib import Path
import sys
import unittest

import cv2 as cv
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from final6 import locate

cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)


def example(n=3, dz=2.0, shift=(0.12, -0.09), relight=False):
    # A textured background plane and a smaller, closer polygon at a second depth.
    # Depths and lateral displacement are used by this generator only.
    rng = np.random.default_rng(62931 + n)
    width, height = 1280, 720
    principal = np.array([638.5, 361.5])
    focal = 925.0
    depth = 11.5
    target = np.array([1.35, -0.90])
    center = principal + focal * target / depth
    box = dict(n=n, theta=0.33, u=center[0], v=center[1], side=158.0)
    angles = box["theta"] - np.pi / 2 - np.pi / n + 2 * np.pi * np.arange(n) / n
    corners = center + np.c_[np.cos(angles), np.sin(angles)] * box["side"] / (2 * np.sin(np.pi / n))
    vertices = np.int32(np.rint(corners))

    def texture():
        low = rng.integers(18, 234, size=(135, 240, 3), dtype=np.uint8)
        return cv.resize(low, (width, height), interpolation=cv.INTER_CUBIC)

    background, foreground = texture(), texture()
    mask = np.zeros((height, width), dtype=np.uint8)
    cv.polylines(mask, [vertices], True, 255, 26, cv.LINE_AA)
    cv.polylines(foreground, [vertices], True, (38, 59, 206), 7, cv.LINE_AA)
    for v in vertices:
        cv.circle(foreground, v, 7, (226, 201, 106), -1)

    def project(frame, z):
        ratio = z / (z + dz)
        offset = (1 - ratio) * principal - focal * np.array(shift) / (z + dz)
        warp = np.column_stack([ratio * np.eye(2), offset])
        return cv.warpAffine(frame, warp, (width, height), borderMode=cv.BORDER_REFLECT_101)

    def composite(fg, bg, m):
        alpha = m.astype(np.float32)[:, :, None] / 255.0
        return (fg * alpha + bg * (1.0 - alpha)).astype(np.uint8)

    first = composite(foreground, background, mask)
    second = composite(project(foreground, depth), project(background, 37.0), project(mask, depth))
    if relight:
        second = cv.convertScaleAbs(second, alpha=0.87, beta=5.0)
    return (first, second, box, principal, focal, dz), target


class TestR6(unittest.TestCase):
    def test_known_synthetic_locations(self):
        for n, dz, movement, relight in [
            (3, 2.0, (0.12, -0.09), False),
            (4, 2.0, (-0.24, 0.18), True),
            (3, 5.0, (-0.09, -0.12), False),
            (4, 5.0, (0.0, 0.0), True),
        ]:
            with self.subTest(sides=n, rise=dz):
                args, target = example(n, dz, movement, relight)
                r = locate(*args)
                self.assertTrue(r["accepted"], r["reason"])
                self.assertLess(math.dist((r["ex"], r["ey"]), target), 0.10)
                self.assertLess(math.dist((r["move_x"], r["move_y"]), movement), 0.03)

    def test_duplicate_or_blank_frame_is_rejected(self):
        (first, _, *calibration), _ = example()
        for invalid in (first.copy(), np.zeros_like(first)):
            self.assertFalse(locate(first, invalid, *calibration)["accepted"])

    def test_invalid_rise_raises(self):
        args, _ = example()
        with self.assertRaises(ValueError):
            locate(*args[:-1], 0.0)


if __name__ == "__main__":
    unittest.main()
