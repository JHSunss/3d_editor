"""Site exchange model. All geometry is relative east, north, up in metres."""

from __future__ import annotations

import json
import math
import re
from datetime import date
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

from .geometry import unit
from .photos import SurveyError

SCHEMA = "sitecad/1"
KINDS = {"panel", "short", "box", "dish", "unknown"}


def dump_json(path, value):
    def cast(v):
        if isinstance(v, np.ndarray):
            return v.tolist()
        if isinstance(v, np.generic):
            return v.item()
        raise TypeError(type(v))

    Path(path).write_text(
        json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2, default=cast) + "\n",
        encoding="utf-8",
    )


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError) as err:
        raise SurveyError(f"Invalid JSON in {Path(path).name}") from err


def empty_site(name, source):
    return {
        "schema": SCHEMA,
        "name": name,
        "revision": "R01",
        "date": date.today().isoformat(),
        "source": source,
        "notes": [],
        "boundary": [],
        "gates": [],
        "footprints": [],
        "routes": [],
        "trays": [],
        "legs": [],
        "members": [],
        "mounts": [],
        "devices": [],
        "top_m": None,
        "tip": None,
        "ground_points": [],
        "tower_points": [],
        "quality": {},
    }


def numeric(value, shape, label):
    try:
        p = np.asarray(value, float)
    except (ValueError, TypeError):
        raise SurveyError(f"Invalid geometry: {label}") from None
    if p.shape != shape or not np.all(np.isfinite(p)) or np.max(np.abs(p), initial=0) > 1e5:
        raise SurveyError(f"Invalid or non-local coordinates: {label}")
    return p


def polyline(pts, dim, label, minimum=2):
    if len(pts) < minimum:
        raise SurveyError(f"Too few vertices for {label}")
    return numeric(pts, (len(pts), dim), label)


def identifier(k):
    if not isinstance(k, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,23}", k):
        raise SurveyError("IDs must be 1–24 ASCII letters, numbers, dashes, dots or underscores: " + str(k))
    return k


def check_label(s, n=40):
    if not isinstance(s, str) or len(s) > n or not s.strip() or any(ord(c) < 32 for c in s) or "%%" in s:
        raise SurveyError(f"Invalid label (max {n} characters)")
    return s


def validate(site):
    """Reject invalid units, ID collisions and contradictory geometry before drafting."""
    if not isinstance(site, dict) or site.get("schema") != SCHEMA:
        raise SurveyError(f"Expected {SCHEMA} ground-relative station JSON")
    check_label(site["name"], 36)
    identifier(site["revision"])
    date.fromisoformat(site["date"])
    check_label(site["source"], 70)
    if site["boundary"]:
        p = polyline(site["boundary"], 2, "boundary", 3)
        area = abs(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1))) / 2
        if area < 0.01:
            raise SurveyError("Invalid station boundary")
    for gate in site["gates"]:
        numeric(gate, (2, 2), "gate")
    for line in site["routes"]:
        polyline(line, 2, "route")
    for line in site["members"]:
        polyline(line, 3, "member")
    if site["tip"] is not None:
        polyline(site["tip"], 3, "rod")
    ids = set()
    for key in ("footprints", "trays", "legs", "mounts", "devices"):
        for item in site.get(key, []):
            k = identifier(item["id"])
            if k.upper() in ids:
                raise SurveyError("Duplicate object ID: " + k)
            ids.add(k.upper())
            if key == "trays":
                polyline(item["outline"], 2, k, 4)
                if "axis" in item:
                    numeric(item["axis"], (2,), k)
                if "rail_axes" in item:
                    numeric(item["rail_axes"], (2, 2, 2), k)
            if key == "footprints":
                polyline(item["outline"], 2, k, 3)
            if key in ("legs", "mounts"):
                pts = polyline(item["points"], 3, k)
                if key == "legs" and not np.all(np.diff(pts[:, 2]) > 0):
                    raise SurveyError(f"{k}: leg points must be ordered by increasing elevation")
            if key != "devices":
                continue
            p = numeric(item["center"], (3,), k)
            if p[2] <= 0:
                raise SurveyError(f"{k} must be above grade")
            if item["kind"] not in KINDS:
                raise SurveyError(f"{k}: unsupported device kind")
            if item.get("support"):
                identifier(item["support"])
            if item.get("status") not in {"candidate", "reviewed", "marked", "synthetic"}:
                raise SurveyError(f"{k}: missing status")
            if item.get("sector"):
                check_label(item["sector"], 8)
            for field in ["width_m", "height_m", "depth_m"]:
                val = item.get(field)
                if val is not None and (not math.isfinite(val) or val <= 0 or val > 100):
                    raise SurveyError(f"{k}: invalid {field}")
            for field in ["azimuth_deg", "tilt_deg", "electrical_deg"]:
                v = item.get(field)
                if v is not None and not (0 <= v < 360 if field == "azimuth_deg" else -90 <= v <= 90):
                    raise SurveyError(f"Bad {field} for {k}")
            if item.get("vertices"):
                vs = polyline(item["vertices"], 3, k, 3)
                if np.any((p < vs.min(0) - 0.01) | (p > vs.max(0) + 0.01)):
                    raise SurveyError(
                        f"{k}: centre is outside the hull. Remove vertices when refitting manually."
                    )
            if item.get("support") and item["support"] not in {i["id"] for i in site["mounts"]}:
                raise SurveyError(f"{k}: missing support {item['support']}")
    for key in ("ground_points", "tower_points"):
        if site.get(key):
            polyline(site[key], 2 if key == "ground_points" else 3, key, 1)
    if site["top_m"] is not None and not (0 < site["top_m"] < 10000):
        raise SurveyError("Invalid tower height")
    if not (site["tower_points"] or site["legs"] or site["devices"]):
        raise SurveyError("No measured tower geometry")
    return site


def compass(az):
    a = np.radians(az)
    return np.array([np.sin(a), np.cos(a)])


def angle(v):
    return math.degrees(math.atan2(v[0], v[1])) % 360


def sector(az):
    if az is None:
        return None
    return "ABC"[int(((az + 60) % 360) // 120)]


def device_vertices(d):
    """Return true hull vertices, a measured face, or just a measured point."""
    if d.get("vertices"):
        return np.asarray(d["vertices"], float)
    c = np.array(d["center"], float)
    if not d.get("width_m") or not d.get("height_m") or d.get("azimuth_deg") is None:
        return np.array([c])
    forward = np.r_[compass(d["azimuth_deg"]), 0.0]
    right = np.array([forward[1], -forward[0], 0])
    tilt = math.radians(d.get("tilt_deg") or 0)
    up = forward * math.sin(tilt) + np.array([0, 0, math.cos(tilt)])
    normal = unit(np.cross(right, up))
    if d["kind"] == "dish":
        coords = [(math.cos(t), math.sin(t)) for t in np.arange(40) * math.pi / 20]
    else:
        coords = [(-1, -1), (-1, 1), (1, 1), (1, -1)]
    return np.array(
        [
            c + right * x * d["width_m"] / 2 + up * y * d["height_m"] / 2 + z * normal
            for x, y in coords
            for z in (-(d.get("depth_m") or 0) / 2, (d.get("depth_m") or 0) / 2)
        ]
    )


def hull(points):
    p = np.unique(np.round(points, 8), axis=0)
    if len(p) < 3 or np.linalg.matrix_rank(p - p.mean(0), tol=1.0e-6) < 2:
        if len(p) <= 1:
            return p
        return p[[0, -1]]
    return p[ConvexHull(p).vertices]


def at_height(path, h):
    p = np.asarray(path, float)
    if not (p[0, 2] <= h <= p[-1, 2]):
        return None
    return np.array([np.interp(h, p[:, 2], p[:, i]) for i in (0, 1)])
