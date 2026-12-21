"""Inspect source evidence without embedding absolute GPS or original filenames in public examples."""
import re
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.optimize import least_squares

from .common import write_document, write_table
from .mesh import patches, read_mesh, refine, runs


def photo_info(path):
    with Image.open(path) as image:
        exif = image.getexif()
        gps = exif.get_ifd(34853) if 34853 in exif else {}
        width, height = image.size
        pose = exif.get(274, 1)

        def coordinate(i):
            parts = gps[i]
            if len(parts) != 3:
                raise ValueError("Invalid DMS")
            sign = gps[i - 1]
            if isinstance(sign, bytes):
                sign = sign.decode("ascii")
            if sign not in (("N", "S") if i == 2 else ("E", "W")):
                raise ValueError("Missing hemisphere")
            return sum(float(x) / 60**j for j, x in enumerate(parts)) * (
                -1 if sign in ("S", "W") else 1
            )

        fix = None
        try:
            lat, lon = coordinate(2), coordinate(4)
            if abs(lat) <= 90 and abs(lon) <= 180:
                alt = (
                    float(gps[6]) * (-1 if gps.get(5) in (1, b"\x01") else 1) if 6 in gps else None
                )
                fix = [lat, lon, alt]
        except (TypeError, ValueError, KeyError, ZeroDivisionError):
            pass
    with Path(path).open("rb") as fh:
        xmp = dict(
            re.findall(
                rb'(?:drone-dji:)?(GpsLatitude|GpsLongitude|AbsoluteAltitude)="([-+0-9.]+)"',
                fh.read(192000),
            )
        )
    extra = None
    try:
        a, b = float(xmp[b"GpsLatitude"]), float(xmp[b"GpsLongitude"])
        z = float(xmp[b"AbsoluteAltitude"]) if b"AbsoluteAltitude" in xmp else None
        if abs(a) <= 90 and abs(b) <= 180:
            extra = [a, b, z]
    except (KeyError, ValueError):
        pass
    return {
        "size": [width, height],
        "orientation": int(pose),
        "gps_ifd": bool(gps),
        "exif": fix,
        "xmp": extra,
    }


def to_enu(gps):
    """Convert paired WGS84 latitude/longitude/height samples to a centered local frame."""
    points = np.asarray(gps, dtype=float)
    if (
        points.ndim != 2
        or points.shape[1] != 3
        or not len(points)
        or not np.all(np.isfinite(points))
    ):
        raise ValueError("Complete latitude, longitude and height required")
    if np.any(np.abs(points[:, :2]) > [90, 180]):
        raise ValueError("Invalid latitude or longitude")
    lat, lon, alt = points.T
    lat, lon = np.radians(lat), np.radians(lon)
    p = lat.mean()
    l = np.angle(np.exp(1j * lon).mean())
    a = 6378137.0
    f = 1 / 298.257223563
    e = f * (2 - f)
    N = a / np.sqrt(1 - e * np.sin(lat) ** 2)
    xyz = np.c_[
        (N + alt) * np.cos(lat) * np.cos(lon),
        (N + alt) * np.cos(lat) * np.sin(lon),
        (N * (1 - e) + alt) * np.sin(lat),
    ]
    E = np.array([-np.sin(l), np.cos(l), 0])
    U = np.array([np.cos(l) * np.cos(p), np.sin(l) * np.cos(p), np.sin(p)])
    return (xyz - xyz.mean(0)) @ np.stack((E, np.cross(U, E), U)).T


def align(pairs):
    """Robust Z-up similarity fit from registered centers. Supports 2D or 3D correspondences."""
    data = np.asarray(pairs, dtype=float)
    if (
        data.ndim != 3
        or data.shape[1] != 2
        or data.shape[2] not in (2, 3)
        or len(data) < 3
        or not np.isfinite(data).all()
    ):
        raise ValueError("Need three or more finite, paired local and metric coordinates")
    A, B = data[:, 0], data[:, 1]
    a = A - A.mean(0)
    b = B - B.mean(0)
    if any(np.linalg.matrix_rank(p[:, :2]) < 2 for p in (a, b)):
        raise ValueError("Non-collinear horizontal control required")
    src = a[:, 0] + 1j * a[:, 1]
    dst = b[:, 0] + 1j * b[:, 1]
    q = np.vdot(src, dst) / np.vdot(src, src)
    if abs(q) < 1e-12:
        raise ValueError("Unobservable scale or mirrored coordinates")

    def rotate(theta):
        R = np.eye(A.shape[1])
        c, s = np.cos(theta), np.sin(theta)
        R[:2, :2] = [[c, -s], [s, c]]
        return R

    def residual(w):
        return (w[1] * (a @ rotate(w[0]).T) + w[2:] - b).ravel()

    start = np.r_[np.angle(q), abs(q), np.zeros(A.shape[1])]
    fit = least_squares(
        residual,
        start,
        bounds=([-np.inf, 1e-12] + [-np.inf] * A.shape[1], np.inf),
        loss="soft_l1",
        f_scale=0.29,
    )
    if not fit.success:
        raise ValueError("Orientation fit failed")
    w = fit.x
    offset = B.mean(0) - A.mean(0) @ rotate(w[0]).T * w[1] + w[2:]
    err = np.linalg.norm(residual(w).reshape(A.shape), axis=1)
    return dict(
        rotation=float((np.degrees(w[0]) + 180) % 360 - 180),
        metres_per_unit=float(w[1]),
        shift_m=offset.tolist(),
        samples=len(A),
        residual_m=err.tolist(),
        median_p95_max_m=np.percentile(err, [50, 95, 100]).tolist(),
    )


def inspect_images(root, out):
    image_paths = sorted(
        p
        for p in Path(root).rglob("*")
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif"}
    )
    records = []
    complete = []
    ids = []
    for i, p in enumerate(image_paths, 1):
        frame = f"P{i:03d}"
        tag = photo_info(p)
        choice = next(
            (
                name
                for name in ("xmp", "exif")
                if tag[name] is not None and tag[name][2] is not None
            ),
            None,
        )
        if choice:
            complete.append(tag[choice])
            ids.append(frame)
        records.append(
            [
                frame,
                p.relative_to(root).as_posix(),
                *tag["size"],
                tag["orientation"],
                tag["gps_ifd"],
                tag["exif"] is not None,
                tag["xmp"] is not None,
                choice,
            ]
        )
    write_table(
        out / "photos.csv",
        [
            "frame",
            "relative_path",
            "width",
            "height",
            "orientation",
            "gps_ifd",
            "valid_exif_xy",
            "valid_xmp_xy",
            "height_source",
        ],
        records,
    )
    if complete:
        write_table(
            out / "camera_enu.csv",
            ["frame", "east_m", "north_m", "up_m"],
            ([k, *q] for k, q in zip(ids, to_enu(complete))),
        )
    return {
        "frames": len(records),
        "gps_xy": sum(x[6] or x[7] for x in records),
        "gps_xyz": len(complete),
    }


def survey(out, mesh=None, photos=None, limit=20, min_faces=5):
    if mesh is None and photos is None:
        raise ValueError("Pass --mesh, --photos or both")
    report = {"scale": None, "north": None}
    if photos:
        if not Path(photos).is_dir():
            raise ValueError("Invalid photo directory")
        report.update(inspect_images(photos, out))
    if mesh:
        v, f = read_mesh(mesh)
        if min_faces < 1:
            raise ValueError("Expected a positive patch size")
        surfaces = patches(v, f, 7, min_faces)
        broad = patches(v, f, 14, min_faces)
        for p in surfaces:
            w, h, _ = p["span"]
            p["rank"] = p["score"] * (1 - abs(p["normal"][2])) ** 3 * min(4, h / w)
        candidates = sorted((p for p in surfaces if p["rank"] > 0), key=lambda p: -p["rank"])
        fits = {}
        for p in candidates[: max(0, limit)]:
            try:
                fits[p["key"]] = refine(v, f, p, 1)
            except ValueError as exc:
                fits[p["key"]] = {"review": str(exc)}
        write_document(out / "faces.json", surfaces)
        write_document(out / "coarse_faces.json", broad)
        write_document(out / "housing_candidates.json", fits)
        step = np.linalg.norm(np.ptp(v, axis=0)) / 300
        write_document(
            out / "upright_candidates.json",
            [{"step": s, "runs": runs(v, s)} for s in [step, 0.55 * step]],
        )
        for label, i, j in [("xy", 0, 1), ("xz", 0, 2), ("yz", 1, 2)]:
            hist = np.histogram2d(v[:, i], v[:, j], bins=800)[0]
            Image.fromarray(np.uint8(255 - np.minimum(255, 90 * np.log1p(hist.T[::-1])))).save(
                out / (label + ".png")
            )
        report.update(
            vertices=len(v), triangles=len(f), fine_patches=len(surfaces), coarse_patches=len(broad)
        )
    write_document(out / "survey.json", report)
    return report
