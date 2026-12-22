"""Reproducible similarity fitting, pinhole camera math, and mark validation."""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

import numpy as np

from .photos import SurveyError


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    if n < 1e-10 or not np.isfinite(n):
        raise SurveyError("Degenerate direction or baseline")
    return v / n


@dataclass
class Transform:
    scale: float
    rotation: np.ndarray
    translation: np.ndarray

    def apply(self, x):
        return np.asarray(x) @ self.rotation.T * self.scale + self.translation

    def as_dict(self):
        return {
            "scale": self.scale,
            "rotation": self.rotation.tolist(),
            "translation": self.translation.tolist(),
        }

    @classmethod
    def from_dict(cls, d):
        return cls(d["scale"], np.array(d["rotation"]), np.array(d["translation"]))


def similarity(source, target):
    x, y = np.asarray(source, float), np.asarray(target, float)
    if (
        x.shape != y.shape
        or x.ndim != 2
        or x.shape[1] != 3
        or len(x) < 3
        or not (np.isfinite(x).all() and np.isfinite(y).all())
    ):
        raise SurveyError("Use at least three finite, paired XYZ controls")
    a, b = x - x.mean(0), y - y.mean(0)
    u, d, vt = np.linalg.svd(b.T @ a)
    if d[1] < max(1e-12, d[0] * 1e-5):
        raise SurveyError("Controls are collinear. Add a well-separated third point.")
    signs = np.array([1.0, 1.0, np.sign(np.linalg.det(u @ vt))])
    rot = (u * signs) @ vt
    scale = float(d @ signs / np.sum(a * a))
    return Transform(scale, rot, y.mean(0) - scale * rot @ x.mean(0))


def robust_fit(source, target, tolerance=1.5):
    """RANSAC on full XYZ, then refit a proper rotation on the consensus."""
    x, y = np.asarray(source, float), np.asarray(target, float)
    if len(x) < 3 or len(x) != len(y) or tolerance <= 0 or not np.isfinite(tolerance):
        raise SurveyError("Insufficient control pairs or invalid alignment tolerance")
    gen = np.random.default_rng(349)
    triples = (
        itertools.combinations(range(len(x)), 3)
        if len(x) <= 16
        else (gen.choice(len(x), 3, replace=False) for _ in range(600))
    )
    best = (0, -np.inf)
    keep = None
    for triple in triples:
        idx = list(triple)
        try:
            fit = similarity(x[idx], y[idx])
        except SurveyError:
            continue
        err = np.linalg.norm(fit.apply(x) - y, axis=1)
        good = err <= tolerance
        score = (int(good.sum()), -np.minimum(err, tolerance).sum())
        if score > best:
            best = score
            keep = good
    need = max(3, math.ceil(0.65 * len(x)))
    if keep is None or sum(keep) < need:
        raise SurveyError(
            "No consistent scale and orientation. Check altitude datum or add ground controls."
        )
    for _ in range(5):
        fit = similarity(x[keep], y[keep])
        err = np.linalg.norm(fit.apply(x) - y, axis=1)
        new = err <= tolerance
        if sum(new) < need:
            raise SurveyError("Alignment support is too low")
        if np.array_equal(new, keep):
            break
        keep = new
    eigen = np.linalg.svd(y[keep] - y[keep].mean(0), compute_uv=False)
    if eigen[1] < 0.04 * eigen[0]:
        raise SurveyError("The camera/control positions are nearly collinear")
    return fit, err, keep


def ray(camera, pixel):
    f, cx, cy, k = camera["params"]
    px, py = pixel
    if not (0 <= px < camera["width"] and 0 <= py < camera["height"]):
        raise SurveyError("Pixel outside the prepared image")
    distorted = (np.asarray(pixel) - [cx, cy]) / f
    q = distorted.copy()
    for _ in range(15):
        den = 1 + k * (q @ q)
        if den < 0.2:
            raise SurveyError("Invalid distortion model near an image edge")
        q = distorted / den
    return unit(np.asarray(camera["rotation"]).T @ np.r_[q, 1.0])


def project(camera, point):
    v = np.asarray(camera["rotation"]) @ (np.asarray(point) - camera["center"])
    if v[2] <= 1e-9:
        return np.array([np.inf, np.inf])
    f, cx, cy, k = camera["params"]
    v = v[:2] / v[2]
    return np.array([cx, cy]) + v * f * (1 + k * (v @ v))


def triangulate(cameras, measurements, *, max_px=5.0, min_deg=3.0):
    """Intersect rays, reject behind-camera, low-parallax and inconsistent clicks."""
    if len(measurements) < 2:
        raise SurveyError("Pick the same feature in two or more different photos.")
    if any(key not in cameras for key in measurements):
        raise SurveyError("A marked frame was not registered.")
    views = [cameras[k] for k in measurements]
    rays = np.array([ray(cameras[k], p) for k, p in measurements.items()])
    centers = np.array([v["center"] for v in views])
    cross = np.linalg.norm(np.cross(rays[:, None, :], rays[None, :, :]), axis=2)
    angle = math.degrees(math.asin(min(float(cross.max()), 1)))
    if angle < min_deg:
        raise SurveyError("Parallax too small. Choose photos farther apart.")
    normal = np.eye(3) - rays[:, :, None] * rays[:, None, :]
    point = np.linalg.lstsq(normal.sum(0), np.einsum("ijk,ik->j", normal, centers), rcond=None)[0]
    errs = [np.linalg.norm(project(cameras[k], point) - p) for k, p in measurements.items()]
    if not np.isfinite(errs).all() or max(errs) > max_px:
        raise SurveyError(
            f"Marks disagree. Worst reprojection error {max(errs):.1f} px (limit {max_px} px)."
        )
    return point, {
        "max_px": round(float(max(errs)), 3),
        "parallax_deg": round(angle, 2),
        "frames": list(measurements),
    }


def align(cameras, marks, gps_tolerance=1.5):
    control = []
    truth = []
    keys = []
    for p in marks:
        if p["kind"] == "control":
            if len(p.get("xyz", [])) != 3:
                raise SurveyError("Each ground control needs an XYZ triplet in metres.")
            control.append(triangulate(cameras, p["pixels"])[0])
            truth.append(p["xyz"])
            keys.append(p["id"])
    if control:
        mode = "supplied-controls"
        fit, err, keep = robust_fit(control, truth, 0.18)
        if not keep.all():
            raise SurveyError("Ground control points disagree. Check coordinates and marks.")
    else:
        mode = "camera-gnss-estimate"
        for k, cam in cameras.items():
            if cam.get("enu") is not None:
                control.append(cam["center"])
                truth.append(cam["enu"])
                keys.append(k)
        if len(control) < 5:
            raise SurveyError(
                "No reliable GNSS scale. Mark 3 or more non-collinear XYZ controls in review.html."
            )
        fit, err, keep = robust_fit(control, truth, gps_tolerance)
        baseline = np.linalg.norm(np.ptp(np.asarray(truth)[keep], axis=0))
        if baseline < max(2, 8 * np.median(err[keep])):
            raise SurveyError("GNSS residuals are too high for the flight baseline. Supply control points.")
    return fit, {
        "method": mode,
        "observations": len(err),
        "inliers": int(keep.sum()),
        "residual_median_m": round(float(np.median(err)), 4),
        "residual_p95_m": round(float(np.percentile(err, 95)), 4),
        "outliers": [k for k, ok in zip(keys, keep) if not ok],
    }
