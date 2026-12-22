"""Deterministic fictional station. This is never a fallback for a failed survey."""

import numpy as np

from .scene import compass, empty_site, sector, validate


def synthetic(name="DEMO-01"):
    site = empty_site(name, "synthetic")
    site["top_m"] = 24.0
    site["tip"] = [[0, 0, 24], [0, 0, 26]]
    site["boundary"] = [[-6.0, -5.0], [6.0, -5.0], [6.0, 5.0], [-6.0, 5.0]]
    site["gates"] = [[[-5.0, -5.0], [-3.4, -5.0]]]

    def box(k, kind, p, w, h):
        shape = [
            [p[0] + x * w, p[1] + y * h] for x, y in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
        ]
        site["footprints"].append(dict(id=k, kind=kind, outline=shape))

    section = []
    for z in range(0, 25, 3):
        a = 1.45 - z * 0.035
        section.append([[a * x, a * y, z] for x, y in [(-1, 1), (1, 1), (1, -1), (-1, -1)]])
    for j in range(4):
        leg = [q[j] for q in section]
        site["legs"].append(dict(id=f"T{j + 1}", points=leg, foot=leg[0][:2]))
        box(f"BASE-{j + 1}", "base", leg[0], 0.6, 0.6)
        for a, b in zip(section, section[1:]):
            site["members"] += [[a[j], b[(j + 1) % 4]], [b[j], a[(j + 1) % 4]], [b[j], b[(j + 1) % 4]]]
    box("SLAB-A", "slab", (-4.0, -0.4), 1.6, 5.7)
    for i in range(3):
        box(f"CB-{i + 1}", "cabinet", (-4.0, -2.4 + 2 * i), 0.80, 1.1)
    site["trays"] = [
        dict(
            id="TRAY-A",
            outline=[[-3.6, -0.625], [-1.0, -0.625], [-1.0, -0.175], [-3.6, -0.175]],
            rail_axes=[[[-3.6, -0.6], [-1, -0.6]], [[-3.6, -0.2], [-1, -0.2]]],
            source="synthetic",
        )
    ]
    site["routes"] = [[[float(x), -0.60], [float(x), -0.20]] for x in np.linspace(-3.55, -1.05, 10)]
    for i, az in enumerate([20.0, 140.0, 260.0]):
        v = compass(az)
        dir_ = np.array([v[1], -v[0]])
        for level, z, dist in [("U", 22.0, 1.55), ("L", 18.0, 1.98)]:
            k = f"{level}{i + 1}"
            c = v * dist
            post = c - 0.31 * v
            site["mounts"].append(dict(id="P-" + k, points=[[*post, z - 1.32], [*post, z + 1.32]]))
            for h in [z - 0.75, z + 0.75]:
                site["members"].append([[0, 0, h], [*post, h]])
            site["devices"].append(
                dict(
                    id="ANT-" + k,
                    kind="panel",
                    center=[*c, z],
                    height_m=2.18,
                    width_m=0.42,
                    depth_m=0.14,
                    status="synthetic",
                    sector=sector(az),
                    support="P-" + k,
                    azimuth_deg=az,
                    tilt_deg=2.5 if level == "U" else 5.0,
                )
            )
            site["devices"].append(
                dict(
                    id="BOX-" + k,
                    kind="box",
                    center=[*(post + 0.26 * dir_), z - 0.31],
                    status="synthetic",
                    vertices=[
                        [*((post + 0.26 * dir_) + a * v + b * dir_), z - 0.31 + h]
                        for h in (-0.23, 0.23)
                        for a in (-0.12, 0.12)
                        for b in (-0.15, 0.15)
                    ],
                    support="P-" + k,
                )
            )
    return validate(site)
