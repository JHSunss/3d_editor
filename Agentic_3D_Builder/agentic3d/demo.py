"""A wholly synthetic tower, generated without customer imagery or site coordinates."""
import numpy as np

from .common import frame, unit

I = np.eye(3)
Z = I[2]


def rect(center, widths, material="zinc", R=I):
    w, d, h = widths
    return dict(tag="rect", m=material, c=list(center), B=R.tolist(), w=w, t=d, h=h)


def run(a, b, radius, material="steel", wall=None):
    R = frame(b - a)[:, [2, 0, 1]]
    d = dict(
        tag="round",
        m=material,
        c=((a + b) * 0.5).tolist(),
        B=R.tolist(),
        h=float(np.linalg.norm(b - a)),
        r=radius,
        k=24,
    )
    if wall is not None:
        d.update(tag="pipe", g=wall)
    return d


def brace(a, b, width=0.05):
    d = run(a, b, width)
    d.pop("r")
    d.pop("k")
    t = width * 0.18
    p = np.array([[0, 0], [width, 0], [width, t], [t, t], [t, width], [0, width]]) - width * 0.5
    d.update(tag="L", poly=p.tolist())
    return d


def sample_plan():
    palette = {
        "zinc": ["a3b8c4", 0.36, 0.67, "Zinc"],
        "steel": ["637983", 0.53, 0.6, "Steel"],
        "concrete": ["999a94", 0.83, 0.04, "Concrete"],
        "white": ["f4f1df", 0.42, 0.1, "Radome"],
        "tint": ["5a9d9a", 0.48, 0.5, "Radio enclosure"],
        "lead": ["20252b", 0.64, 0.0, "Flexible jacket"],
        "tag": ["ee9d42", 0.46, 0.32, "Sleeve"],
    }
    parts = []

    def add(key, kind, group, support, center, solids, **meta):
        parts.append(
            dict(
                id=key,
                kind=kind,
                group=group,
                support=support,
                center=list(center),
                evidence="Synthetic fixture",
                assumed=True,
                solids=solids,
                **meta,
            )
        )

    pad = np.array([0.0, 0.0, -0.12])
    add("SLAB-01", "Foundation", "base", "Site", pad, [rect(pad, [3.7, 3.5, 0.24], "concrete")])

    def leg(i, z):
        a = np.radians(120 * i + 30)
        return np.array([np.cos(a), np.sin(a), 0.0]) * (1.32 - z * 0.08) + Z * z

    for i in range(3):
        a, b = leg(i, 0), leg(i, 8)
        add(
            f"LEG-{i}",
            "Hollow leg",
            "legs",
            "SLAB-01",
            (a + b) * 0.5,
            [run(a, b, 0.072, wall=0.008), rect(a + Z * 0.04, [0.37, 0.37, 0.08], "steel")],
        )
    for i in range(3):
        for j in range(5):
            a, b = leg(i, j * 1.6), leg((i + 1) % 3, j * 1.6)
            c, d = leg(i, j * 1.6 + 1.6), leg((i + 1) % 3, j * 1.6 + 1.6)
            out = unit((a + b) * 0.5 - Z * a[2]) * 0.033
            add(
                f"WEB-{i}-{j}",
                "Angle bracing",
                "web",
                f"LEG-{i}",
                (a + b + c + d) * 0.25,
                [brace(a + out, d + out), brace(b - out, c - out), run(c, d, 0.035, "zinc")],
            )
            add(
                f"NODE-{i}-{j}",
                "Joint plate",
                "joint",
                f"LEG-{i}",
                c,
                [
                    rect(c, [0.18, 0.18, 0.094], "steel"),
                    run(c - 0.107 * unit(out), c + 0.107 * unit(out), 0.026, "tag"),
                ],
            )
    for i, tilt in enumerate((2.5, 6.0, 4.0)):
        angle = np.radians(120 * i + 30)
        direction = np.array([np.cos(angle), np.sin(angle), 0.0])
        right = unit(np.cross(direction, Z))
        pole = direction * 1.12 + Z * 7.38
        hardware = [run(pole - Z * 1.33, pole + Z * 1.33, 0.047, "zinc", 0.005)]
        for z in (6.5, 7.88):
            hardware.append(run(leg(i, z), 1.12 * direction + Z * z, 0.036, "steel"))
        add(f"POST-{i}", "Offset pole", "posts", f"LEG-{i}", pole, hardware)
        a = np.radians(tilt)
        n = np.cos(a) * direction - np.sin(a) * Z
        R = frame(n)
        center = pole + 0.35 * direction + Z * 0.17
        w, t, h = 0.38, 0.14, 2.08
        clamp = []
        for sign in (-1, 1):
            back = center - n * t * 0.5 + R[:, 2] * (0.76 * sign)
            anchor = pole.copy()
            anchor[2] = back[2]
            clamp.extend(
                [run(anchor, back, 0.032), run(anchor - 0.04 * Z, anchor + 0.04 * Z, 0.066, "tag")]
            )
        add(f"CL-{i}", "Adjustable bracket", "joint", f"POST-{i}", pole + 0.14 * direction, clamp)
        add(
            f"PANEL-{i}",
            "Panel",
            "antenna",
            f"POST-{i}",
            center,
            [rect(center, [w, t, h], "white", R)],
            role="antenna",
            R=R.tolist(),
            n=n.tolist(),
            size=[w, t, h],
            shape="box",
            attachment=f"CL-{i}",
        )
        radio = pole + right * 0.245 - 0.025 * direction + Z * 0.085
        U = frame(direction)
        rw, rt, rh = 0.35, 0.176, 0.49
        fins = [rect(radio - direction * 0.012, [rw, rt - 0.024, rh], "tint", U)]
        for x in np.linspace(-0.15, 0.15, 11):
            fins.append(
                rect(
                    radio + right * x + direction * (rt / 2 - 0.012),
                    [0.011, 0.024, 0.411],
                    "zinc",
                    U,
                )
            )
        anchor = pole + Z * 0.085
        lugs = []
        for z in (-0.13, 0.13):
            lugs.append(run(anchor + Z * z, radio + Z * z - right * rw * 0.5, 0.028, "zinc"))
            lugs.append(
                run(anchor + Z * (z - 0.025), anchor + Z * (z + 0.025), 0.062, "steel", 0.018)
            )
        add(f"RADIO-CLAMP-{i}", "Side mount", "joint", f"POST-{i}", anchor, lugs)
        add(
            f"RADIO-{i}",
            "Radio candidate",
            "radio",
            f"POST-{i}",
            radio,
            fins,
            role="radio",
            R=U.tolist(),
            size=[rw, rt, rh],
            class_status="Synthetic",
            attachment=f"RADIO-CLAMP-{i}",
        )
        end = center - R[:, 2] * (h * 0.5)
        path = [
            end,
            end - 0.12 * Z,
            end - 0.32 * Z - 0.044 * direction,
            end - 0.4 * Z - 0.15 * direction,
            end - 0.41 * Z - 0.29 * direction,
            end - 0.36 * Z - 0.39 * direction,
            end - 0.2 * Z - 0.46 * direction,
        ]
        add(
            f"LEAD-{i}",
            "Visible lead",
            "feed",
            f"PANEL-{i}",
            np.mean(path, 0),
            [dict(tag="sweep", xyz=np.array(path).tolist(), r=0.014, k=12, m="lead")],
            near_end=f"PANEL-{i}",
            other_end="unresolved",
        )
    return dict(
        project_id="synthetic-lattice",
        title="Synthetic tower",
        units="m",
        source="Parametric demonstration. No field observations.",
        datum="Top of synthetic slab",
        origin=[0.0, 0.0, 0.0],
        rotation=0.0,
        metres_per_unit=1.0,
        roots=["Site"],
        palette=palette,
        groups={g: g.title() for g in sorted({o["group"] for o in parts})},
        objects=parts,
    )
