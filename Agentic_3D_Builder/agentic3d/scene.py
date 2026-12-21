"""Validate support topology, measure modeled housings and derive a traceable ledger."""
from collections import Counter
from copy import deepcopy
import math
import re

import numpy as np

from .common import basis, orientation, positive, unit, vector, write_document, write_table
from .geometry import shape


def prepare(doc):
    plan = deepcopy(doc)
    if plan.get("units", "m") != "m":
        raise ValueError("Only metric scene geometry is supported")
    plan["units"] = "m"
    positive(plan["metres_per_unit"], "scale")
    vector(plan["origin"])
    angle = plan.get("rotation")
    if angle is not None and not math.isfinite(angle):
        raise ValueError("Invalid grid north correction")
    plan["rotation"] = angle
    for key in ("datum", "title"):
        if not isinstance(plan.get(key), str) or not plan[key].strip():
            raise ValueError(f"Missing {key}")
    nodes = plan.get("objects", [])
    roots = set(plan.get("roots", ["Site"]))
    ids = [row["id"] for row in nodes]
    if not ids or len(ids) != len(set(ids)) or roots.intersection(ids):
        raise ValueError("Empty, conflicting or duplicate instance ID")
    for name, (color, rough, metal, label) in plan["palette"].items():
        if not re.fullmatch("[A-Fa-f0-9]{6}", color) or not (0 <= rough <= 1 and 0 <= metal <= 1):
            raise ValueError(f"Invalid material {name}")
    index = {row["id"]: row for row in nodes}
    for row in nodes:
        key = row["id"]
        if (
            not isinstance(key, str)
            or not key.strip()
            or not row.get("kind")
            or row["group"] not in plan["groups"]
        ):
            raise ValueError(f"Invalid ID, kind or group on {key}")
        if not isinstance(row.get("evidence"), str) or not row["evidence"].strip():
            raise ValueError(f"Missing evidence on {key}")
        if not isinstance(row.get("assumed"), bool):
            raise ValueError(f"Missing assumption status on {key}")
        seen = set()
        ref = key
        while ref not in roots:
            if ref in seen:
                raise ValueError(f"Support cycle at {ref}")
            seen.add(ref)
            if ref not in index:
                raise ValueError(f"Unresolved support {ref} for {key}")
            ref = index[ref].get("support")
        if "attachment" in row and row["attachment"] not in index:
            raise ValueError(f"Missing attachment for {key}")
        if "near_end" in row and row["near_end"] != "unresolved" and row["near_end"] not in index:
            raise ValueError(f"Missing near endpoint for {key}")
        if "near_end" in row:
            row.setdefault("other_end", "unresolved")
            if row["other_end"] != "unresolved" and row["other_end"] not in index:
                raise ValueError(f"Missing far endpoint for {key}")
        if not row.get("solids") or any(t["m"] not in plan["palette"] for t in row["solids"]):
            raise ValueError(f"Missing solid or material on {key}")
        row.setdefault("note", "")
        vector(row["center"])
        R = basis(row.get("R", np.eye(3)))
        if "role" in row:
            if row["role"] not in ("antenna", "radio") or np.any(vector(row["size"]) <= 0):
                raise ValueError(f"Invalid equipment on {key}")
            row["R"] = R.tolist()
            if row["role"] == "antenna":
                n = unit(row.get("n", R[:, 1]))
                if not np.allclose(n, R[:, 1], atol=1e-5):
                    raise ValueError(f"Outward normal disagrees with local Y for {key}")
                row["n"] = n.tolist()
                row.update(orientation(n, angle))
    return plan


def dimensions(row):
    """Width, depth and length. A disk stores diameter, diameter and axial depth."""
    w, d, h = row["size"]
    return (w, h, w) if row.get("shape") == "disk" else (w, d, h)


def measure(row, world, tolerance=0.002):
    """Recompute extents from vertices. Do not use projected world spans as panel length."""
    lo, hi = world.min(0), world.max(0)
    m = {"id": row["id"], "bounds_m": [lo.tolist(), hi.tolist()], "span_m": (hi - lo).tolist()}
    if "role" in row:
        rot = np.asarray(row["R"])
        local = world @ rot
        bottom, top = local.min(0), local.max(0)
        c = ((bottom + top) * 0.5) @ rot.T
        err = float(max(abs((top - bottom) - dimensions(row))))
        dc = float(np.linalg.norm(c - row["center"]))
        if max(err, dc) > tolerance:
            raise ValueError(
                f"{row['id']}: housing disagrees with geometry (span {err:.6g}, center {dc:.6g} m)"
            )
        m.update(
            center_m=c.tolist(), size_m=(top - bottom).tolist(), span_error_m=err, center_error_m=dc
        )
    return m


def analyze(plan):
    measured = {}
    nv = nf = 0
    for row in plan["objects"]:
        try:
            v, f, *_ = shape(row)
            measured[row["id"]] = measure(row, v)
        except (ValueError, KeyError) as exc:
            raise ValueError(f"{row['id']}: {exc}") from exc
        nv += len(v)
        nf += len(f)
    return {
        "objects": len(measured),
        "solids": sum(len(o["solids"]) for o in plan["objects"]),
        "vertices": nv,
        "polygons": nf,
        "groups": dict(Counter(r["group"] for r in plan["objects"])),
        "units": "m",
        "measurements": measured,
    }


def write_ledger(out, plan, audit):
    inventory = []
    devices = []
    wires = []
    ends = Counter(o.get("near_end") for o in plan["objects"])
    for row in plan["objects"]:
        key = row["id"]
        m = audit["measurements"][key]
        inventory.append(
            [
                key,
                row["kind"],
                row["group"],
                row["support"],
                *row["center"],
                *m["span_m"],
                row["assumed"],
                row["evidence"],
                row["note"],
            ]
        )
        if row.get("role"):
            low, high = m["bounds_m"]
            devices.append(
                [
                    key,
                    row["role"],
                    row["support"],
                    m["center_m"][2],
                    high[2],
                    low[2],
                    *m["size_m"],
                    row.get("azimuth_true_deg"),
                    row.get("mechanical_down_deg"),
                    row.get("sector"),
                    ends[key],
                    row.get("class_status", ""),
                    row["evidence"],
                ]
            )
        if "near_end" in row:
            length = sum(
                np.linalg.norm(np.diff(s["xyz"], axis=0), axis=1).sum()
                for s in row["solids"]
                if s["tag"] == "sweep"
            )
            wires.append([key, row["near_end"], row["other_end"], length, row["evidence"]])
    write_table(
        out / "inventory.csv",
        [
            "id",
            "kind",
            "group",
            "support",
            "x_m",
            "y_m",
            "z_m",
            "span_x_m",
            "span_y_m",
            "span_z_m",
            "assumed",
            "evidence",
            "note",
        ],
        inventory,
    )
    write_table(
        out / "equipment.csv",
        [
            "id",
            "role",
            "support",
            "height_m",
            "top_m",
            "bottom_m",
            "width_m",
            "depth_m",
            "length_m",
            "azimuth_deg",
            "mechanical_down_deg",
            "sector",
            "visible_ends",
            "status",
            "evidence",
        ],
        devices,
    )
    write_table(
        out / "cables.csv", ["id", "near_end", "other_end", "visible_path_m", "evidence"], wires
    )
    write_document(out / "audit.json", audit)
