"""Shared public data contracts. All geometry downstream of the survey is metric."""
import csv
import gzip
import json
from pathlib import Path

import numpy as np


def read_document(file):
    path = Path(file)
    opener = gzip.open if path.suffix.lower() == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig") as stream:
        return json.load(stream)


def native(value):
    if isinstance(value, (np.ndarray, np.generic)):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(type(value))


def write_document(path, value):
    Path(path).write_text(
        json.dumps(value, default=native, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        encoding="utf8",
    )


def write_table(path, header, rows):
    """Neutralize spreadsheet formulas in evidence labels while retaining numeric cells."""

    def cell(x):
        if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + x
        return x

    with Path(path).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows([cell(x) for x in row] for row in rows)


def vector(v, shape=(3,)):
    a = np.asarray(v, dtype=float)
    if a.shape != shape or not np.isfinite(a).all():
        raise ValueError(f"Expected a finite array of shape {shape}")
    return a


def unit(v):
    a = vector(v)
    length = np.linalg.norm(a)
    if length < 1e-10:
        raise ValueError("Zero direction")
    return a / length


def basis(R):
    a = vector(R, (3, 3))
    if not (np.allclose(a.T @ a, np.eye(3), atol=2e-6) and np.linalg.det(a) > 0):
        raise ValueError("Axes must be orthonormal and right-handed")
    return a


def sector(azimuth):
    """Half-up rounding before wrapping, including the 359.5 degree seam."""
    if azimuth is None:
        return None
    k = int(np.floor(azimuth + 0.5)) % 360
    return "A" if k <= 60 or k >= 301 else ("B" if k <= 180 else "C")


def orientation(normal, north_ccw_deg):
    """X east, Y grid north, Z up. Rotate XY counterclockwise to align with ENU."""
    x, y, z = unit(normal)
    horizontal = np.hypot(x, y)
    down = float(np.degrees(np.arctan2(-z, horizontal)))
    az = None
    if north_ccw_deg is not None and horizontal > 1e-9:
        az = float((np.degrees(np.arctan2(x, y)) - north_ccw_deg) % 360)
        if az >= 360:
            az = 0.0
    return {"azimuth_true_deg": az, "mechanical_down_deg": down, "sector": sector(az)}


def frame(normal):
    """Local Y is the outward normal. The outer surface faces positive Y."""
    n = unit(normal)
    x = unit(np.cross(n, [0.0, 0.0, 1.0] if abs(n[2]) < 0.999999 else [1.0, 0.0, 0.0]))
    return np.column_stack((x, n, np.cross(x, n)))


def positive(x, label):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not np.isfinite(x) or x <= 0:
        raise ValueError(f"{label} must be positive and finite")
