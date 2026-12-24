"""Small fictional orbit. Deliberately non-divisible holdout and partial CUDA tiles."""
import struct
from pathlib import Path

import numpy as np
from PIL import Image
from PIL.TiffImagePlugin import IFDRational

from colmap_io import rotmat2qvec


def exif_for(center):
    def angle(x):
        return (
            IFDRational(1),
            IFDRational(0),
            IFDRational(round(1e6 * (5 + x * 3600 / 111000)), 10**6),
        )

    exif = Image.Exif()
    exif[34853] = {
        1: "N",
        2: angle(center[1]),
        3: "E",
        4: angle(center[0]),
        5: b"\x00",
        6: IFDRational(round((100 + center[2]) * 100), 100),
    }
    return exif


def fixture(base, n=73, points=2304):
    root = Path(base) / "stage"
    images = root / "images"
    sparse = root / "sparse" / "0"
    photos = Path(base) / "photos"
    for d in (images, sparse, photos):
        d.mkdir(parents=True)
    w, h = 198, 134
    (sparse / "cameras.bin").write_bytes(struct.pack("<QiiQQ4d", 1, 1, 1, w, h, 158, 158, w / 2, h / 2))
    ys, xs = np.mgrid[:h, :w]
    rgb = np.stack([60 + (xs + ys) % 100, 90 + xs % 80, 120 + ys % 100], axis=2).astype("uint8")
    names = []
    with (sparse / "images.bin").open("wb") as f:
        f.write(struct.pack("<Q", n))
        for k in range(n):
            group = min(3, k * 4 // n)
            theta = 2 * np.pi * k * 4 / n
            center = np.array([8 * np.cos(theta), 8 * np.sin(theta), group - 1.5])
            z = -center / np.linalg.norm(center)
            x = np.cross(z, [0.0, 0.0, 1.0])
            x /= np.linalg.norm(x)
            R = np.stack((x, np.cross(z, x), z))
            q = rotmat2qvec(R)
            t = -R @ center
            name = f"frame_{k:04d}.JPG"
            names.append(name)
            f.write(
                struct.pack("<i7di", k + 1, *q, *t, 1) + name.encode() + b"\x00" + struct.pack("<Q", 0)
            )
            im = Image.fromarray(rgb)
            im.save(images / name)
            if k % 8:  # Never provide the withheld originals or their GPS.
                im.save(photos / name, exif=exif_for(center))
    rng = np.random.default_rng(13)
    with (sparse / "points3D.bin").open("wb") as f:
        f.write(struct.pack("<Q", points))
        for j in range(points):
            p = rng.uniform([-1.8, -1.8, -2.2], [1.8, 1.8, 2.2])
            f.write(struct.pack("<Q3d3BdQ", j + 1, *p, 100, 120, 160, 0.25, 0))
    return root, photos, names
