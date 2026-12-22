"""Local-only photo ingest. Absolute GNSS coordinates stay in memory."""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

EXTENSIONS = {".jpg", ".jpeg", ".tif", ".tiff", ".png"}


class SurveyError(ValueError):
    """Invalid or insufficient observations. Never substitute demo geometry."""


@dataclass
class Frame:
    id: str
    file: str
    sha256: str
    width: int
    height: int
    focal_px: float | None
    gps: tuple[float, float, float] | None
    yaw: float | None
    pitch: float | None
    orientation: int = 1
    enu: np.ndarray | None = None

    def public(self):
        return dict(
            id=self.id,
            file=self.file,
            sha256=self.sha256,
            width=self.width,
            height=self.height,
            focal_px=self.focal_px,
            has_position=self.enu is not None,
            yaw=self.yaw,
            pitch=self.pitch,
        )


def number(value):
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (ValueError, TypeError, OverflowError, ZeroDivisionError):
        return None


def xmp_numbers(header):
    return {
        k.decode("ascii"): number(v)
        for k, v in re.findall(rb'(?:drone-dji|Camera):(\w+)\s*=\s*["\x27]([+\-.0-9eE]+)["\x27]', header)
    }


def gps_position(xmp, gps_ifd):
    """Use a complete fix from one source. Relative altitude alone is not a fix."""

    def valid(lat, lon, h):
        if None in (lat, lon, h) or abs(lat) > 90 or abs(lon) > 180 or (lat == 0 and lon == 0):
            return None
        return float(lat), float(lon), float(h)

    fix = valid(
        xmp.get("GpsLatitude"),
        xmp.get("GpsLongitude", xmp.get("GpsLongtitude")),
        xmp.get("AbsoluteAltitude"),
    )
    if fix is not None:
        return fix

    def dms(d, ref):
        if isinstance(ref, bytes):
            ref = ref.decode("ascii")
        if ref not in ("N", "S", "W", "E"):
            raise ValueError("Invalid GPS hemisphere")
        return (float(d[0]) + float(d[1]) / 60 + float(d[2]) / 3600) * (-1 if ref in ("S", "W") else 1)

    try:
        alt = float(gps_ifd[6]) * (-1 if gps_ifd.get(5) in (1, b"\x01") else 1)
        return valid(number(dms(gps_ifd[2], gps_ifd[1])), number(dms(gps_ifd[4], gps_ifd[3])), number(alt))
    except (ValueError, TypeError, KeyError, IndexError, ZeroDivisionError):
        return None


def local_enu(fixes):
    """WGS84 ECEF -> local tangent plane relative to the first camera."""
    data = np.asarray(fixes, dtype=float)
    lat, lon = np.radians(data[:, :2]).T
    h = data[:, 2]
    a, e2 = 6378137.0, 6.6943799901413165e-3
    r = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    xyz = np.column_stack(
        (
            (r + h) * np.cos(lat) * np.cos(lon),
            (r + h) * np.cos(lat) * np.sin(lon),
            ((1 - e2) * r + h) * np.sin(lat),
        )
    )
    s, c = math.sin(lat[0]), math.cos(lat[0])
    p, q = math.sin(lon[0]), math.cos(lon[0])
    basis = np.array([[-p, q, 0], [-s * q, -s * p, c], [c * q, c * p, s]])
    return (xyz - xyz[0]) @ basis.T


def inventory(folder: Path):
    if not folder.is_dir():
        raise SurveyError(f"Photo directory does not exist: {folder}")
    candidates = sorted(
        (
            p
            for p in folder.rglob("*")
            if p.is_file()
            and p.suffix.lower() in EXTENSIONS
            and not p.is_symlink()
            and p.resolve().is_relative_to(folder.resolve())
        ),
        key=lambda p: p.relative_to(folder).as_posix().casefold(),
    )
    frames = []
    skipped = []
    seen = {}
    for path in candidates:
        file = path.relative_to(folder).as_posix()
        try:
            with path.open("rb") as f:
                header = f.read(256 * 1024)
                digest = hashlib.sha256(header)
                for buf in iter(lambda: f.read(1024**2), b""):
                    digest.update(buf)
            key = digest.hexdigest()
            if key in seen:
                skipped.append(dict(file=file, reason="duplicate", duplicate_of=seen[key]))
                continue
            xm = xmp_numbers(header)
            with Image.open(path) as im:
                w, h = im.size
                ex = im.getexif()
                pos = gps_position(xm, ex.get_ifd(34853))
                ori = ex.get(274, 1)
                f35 = number(ex.get_ifd(34665).get(41989))
                focal = xm.get("CalibratedFocalLength") or (f35 and max(w, h) * f35 / 36)
                if focal and not 0.15 * max(w, h) < focal < 10 * max(w, h):
                    focal = None
                if ori in (5, 6, 7, 8):
                    w, h = h, w
            fid = f"P{len(frames) + 1:04d}"
            frames.append(
                Frame(
                    fid,
                    file,
                    key,
                    w,
                    h,
                    focal or None,
                    pos,
                    xm.get("GimbalYawDegree"),
                    xm.get("GimbalPitchDegree"),
                    ori,
                )
            )
            seen[key] = fid
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as err:
            skipped.append(dict(file=file, reason=type(err).__name__))
    if not frames:
        raise SurveyError("No readable photos. Select the image folder, not a zip archive.")
    valid = [f for f in frames if f.gps is not None]
    if valid:
        for f, point in zip(valid, local_enu([f.gps for f in valid])):
            f.enu = point
            f.gps = None
    return frames, skipped


def prepare_images(folder, frames, dest, max_side):
    """Sanitized, orientation-normalized survey images used by SfM and the reviewer."""
    dest.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(frames):
        try:
            with Image.open(folder / f.file) as source:
                ratio = min(1, max_side / max(source.size))
                source.draft("RGB", tuple(math.ceil(dim * ratio) for dim in source.size))
                photo = ImageOps.exif_transpose(source)
                photo.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
                rgb = photo.convert("RGB")
                rgb.info.clear()
                rgb.save(dest / (f.id + ".jpg"), quality=94, subsampling=0)
        except (OSError, ValueError) as exc:
            raise SurveyError(f"Cannot decode {f.id}: {exc}") from exc
        if (i + 1) % 25 == 0:
            print(f"Prepared {i + 1}/{len(frames)} images", flush=True)
