"""Dependency-free local WebGL review: model buffers and evidence labels live in one file."""
from base64 import b64encode
import gzip
from importlib.resources import files
import json

import numpy as np

from .geometry import rgb, shape


def triangulate(vertices, face):
    """Convex fan for simple caps, ear clipping for re-entrant angle and channel sections."""
    if len(face) == 3:
        return [face]
    pts = vertices[list(face)]
    if len(face) == 4:
        return [(face[0], face[1], face[2]), (face[0], face[2], face[3])]
    n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
    xy = np.delete(pts, np.argmax(abs(n)), axis=1)

    def cross(a, b):
        return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]

    side = np.roll(xy, -1, axis=0) - xy
    turns = cross(side, np.roll(side, -1, axis=0))
    if (turns >= -1e-12).all() or (turns <= 1e-12).all():
        return [(face[0], face[i - 1], face[i]) for i in range(2, len(face))]
    sign = np.sign(cross(xy, np.roll(xy, -1, axis=0)).sum())
    order = list(range(len(face)))
    result = []
    while len(order) > 3:
        for j, b in enumerate(order):
            a, c = order[j - 1], order[(j + 1) % len(order)]
            tri = xy[[a, b, c]]
            if sign * cross(tri[1] - tri[0], tri[2] - tri[0]) <= 0:
                continue
            other = xy[[k for k in order if k not in (a, b, c)]]
            edges = np.roll(tri, -1, axis=0) - tri
            inside = sign * cross(edges, other[:, None] - tri)
            if np.any(np.all(inside >= -1e-12, axis=1)):
                continue
            result.append((face[a], face[b], face[c]))
            del order[j]
            break
        else:
            raise ValueError("Invalid or self-intersecting profile")
    return result + [tuple(face[i] for i in order)]


def generate_viewer(path, plan, audit):
    metadata = []
    buffers = []
    if len(plan["objects"]) > 65534:
        raise ValueError("Use --no-viewer for more than 65,534 objects")
    colors = {k: rgb(v[0]) for k, v in plan["palette"].items()}
    dtype = np.dtype(
        [("pos", "<f4", 3), ("rgb", "u1", 3), ("pad", "u1"), ("id", "<u2"), ("padding", "<u2")]
    )
    for index, row in enumerate(plan["objects"], 1):
        v, faces, _, paints, *_ = shape(row)
        tri = []
        base = []
        for face, paint in zip(faces, paints):
            triangles = triangulate(v, face)
            tri.extend(triangles)
            base.extend([colors[paint]] * len(triangles))
        points = v[np.asarray(tri)]
        n = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-12)
        light = (
            0.64
            + 0.31 * np.maximum(n @ [0.46, -0.63, 0.64], 0)
            + 0.21 * np.maximum(n @ [-0.65, 0.44, 0.61], 0)
        )
        buf = np.zeros((len(points), 3), dtype=dtype)
        buf["pos"] = points
        buf["rgb"] = np.clip(255 * np.asarray(base) * light[:, None], 0, 255).astype("u1")[
            :, None, :
        ]
        buf["id"] = index
        buffers.append(buf.tobytes())
        item = {
            k: row[k]
            for k in (
                "id",
                "kind",
                "group",
                "support",
                "center",
                "evidence",
                "assumed",
                "note",
                "role",
                "n",
                "sector",
                "mechanical_down_deg",
                "azimuth_true_deg",
                "attachment",
                "other_end",
            )
            if k in row
        }
        item["bounds"] = audit["measurements"][row["id"]]["bounds_m"]
        metadata.append(item)
    packed = b64encode(gzip.compress(b"".join(buffers), compresslevel=5, mtime=0)).decode("ascii")
    info = json.dumps(
        {"objects": metadata, "title": plan["title"], "datum": plan["datum"]},
        ensure_ascii=False,
        allow_nan=False,
    )
    # Place untrusted evidence in a non-executable JSON block and never render it as HTML.
    template = files("agentic3d").joinpath("review.html").read_text(encoding="utf8")
    path.write_text(
        template.replace("__PAYLOAD__", packed).replace("__DATA__", info.replace("<", r"\u003c")),
        encoding="utf8",
    )
