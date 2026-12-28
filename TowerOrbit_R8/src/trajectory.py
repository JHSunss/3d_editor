"""Station-blind generator. No mesh, target coordinate, tower height or per-index mask enters generate()."""
from core import *
from dataclasses import dataclass, asdict
from typing import Tuple


# A turn is (radius start,end, relative height start,end, optical pitch start,end, second pitch shift)
def level(r, z, p, extra=0):
    return (float(r), float(r), float(z), float(z), float(p), float(p), float(extra))


def slope(r1, r2, z1, z2, p1, p2, extra=0):
    return tuple(map(float, (r1, r2, z1, z2, p1, p2, extra)))


@dataclass(frozen=True)
class Route:
    family: str
    n: int
    turns: tuple

    @property
    def count(self):
        return self.n * len(self.turns)

    @property
    def photos(self):
        return self.count + self.n * sum(bool(x[6]) for x in self.turns)

    @property
    def code(self):
        token = json.dumps([self.n, self.turns], separators=(",", ":"))
        return hashlib.sha256(token.encode("ascii")).hexdigest()[:14]

    def dict(self):
        return dict(id=self.code, **asdict(self))


def from_dict(m):
    r = Route(m["family"], int(m["n"]), tuple(tuple(a) for a in m["turns"]))
    assert r.code == m["id"]
    return r


A = Route(
    "origin", 36, (level(14, -9.4, -50), level(8, -6.4, -20), level(8, -3.6, -20), level(14, 0, -50))
)


def sweep(n, turn):
    # Half-open azimuth. Midpoint sample in each vertical cell. No repeated end point.
    x = np.arange(n)
    t = (x + 0.5) / n
    d = np.array(turn)
    r, z, pitch = [d[j] + (d[j + 1] - d[j]) * t for j in (0, 2, 4)]
    offset = d[7] if len(d)>7 else 0.
    if len(d)>8:
        # R7: uniform angular positions, optional recurring tilt schedule. At most two shots per centre.
        period,shift,replace=map(int,d[8:11])
        assert period==0 or (0<period<=n and n%period==0 and 0<=shift<period)
        mask=(x%period)==shift if period else np.zeros(n,bool)
        if replace:
            pitch=np.where(mask,pitch+d[6],pitch)
            extra=pitch
        else:
            extra=np.where(mask,pitch+d[6],pitch)
        return np.stack([-2 * np.pi * (x+offset) / n,r,z,pitch,extra],axis=-1)
    return np.stack([-2 * np.pi * (x+offset) / n, r, z, pitch, np.where(d[6], pitch + d[6], pitch)], axis=-1)


def generate(route):
    # Local z=0 is the aircraft position at completion of marking, not the physical mast tip.
    return np.vstack([sweep(n, x) for n,x in zip(getattr(route,"counts",[route.n]*len(route.turns)),route.turns)])


def relative_positions(t):
    return np.c_[t[:, 1] * np.cos(t[:, 0]), t[:, 1] * np.sin(t[:, 0]), t[:, 2]]


def orient(a, p):
    co = np.cos(a)
    si = np.sin(a)
    c = np.cos(p)
    s = np.sin(p)
    rot = np.empty((len(a), 3, 3))
    rot[:, 0] = np.c_[-si, co, np.zeros(len(a))]
    rot[:, 1] = np.c_[-co * s, -si * s, -c]
    rot[:, 2] = np.c_[-co * c, -si * c, s]
    return rot


def place(t, marked, start, p_bias=0):
    # Baking the nuisance geometry after route generation keeps field policies site-blind.
    a = t[:, 0] + np.deg2rad(start)
    pos = np.column_stack([t[:, 1] * np.cos(a), t[:, 1] * np.sin(a), t[:, 2]]) + np.asarray(marked)
    m = orient(a, np.radians(t[:, 3] + p_bias))
    n = orient(a, np.radians(t[:, 4] + p_bias))
    return np.ascontiguousarray(pos), m, n, t[:, 3] != t[:, 4]


# Relative move models from the two R1 stop-and-shoot interval anchors, not battery telemetry.
INNER = 1.4110380722014797
OUTER = 2.4259581791097755


def components(route):
    t = generate(route)
    xyz = relative_positions(t)
    vec = np.diff(np.vstack([np.zeros((1, 3)), xyz]), axis=0)
    step = np.linalg.norm(vec, axis=1)
    assert np.all(step > 1e-4)
    extra = np.where(t[:, 4] < t[:, 3], 2.2, np.where(t[:, 4] > t[:, 3], 3.6, 0.0))
    pchange = np.abs(np.diff(t[:, 3])).sum()
    # separate long links: departure, ring transitions or steps outside calibration.
    extra_link = step > OUTER + 0.1
    return dict(
        stops=route.count,
        photos=route.photos,
        arc=round(360.0 / route.n, 5),
        length=step.sum(),
        entry=step[0],
        sweep_length=step[1:].sum(),
        step_max=step[1:].max(),
        reach=np.count_nonzero(extra_link),
        zup=np.maximum(vec[:, 2], 0).sum(),
        zdown=np.maximum(-vec[:, 2], 0).sum(),
        tilt=pchange,
        add_time=extra.sum(),
        linear=step[~extra_link].sum(),
        long=step[extra_link].sum(),
        root=np.sqrt(step[~extra_link]).sum(),
        rootlong=np.sqrt(step[extra_link]).sum(),
        rlow=np.min(t[:, 1]),
        rhigh=np.max(t[:, 1]),
        zmin=t[:, 2].min(),
        zmax=t[:, 2].max(),
    )


def motion(row, q, rho=1.1, long=1, up=0, down=0, tilt=0, extra=1, initial=1):
    # Add optional stress costs in hover-equivalent seconds; there is no 20% fixed takeoff share.
    kval = (271 / 70 - 229 / 70) / (OUTER**q - INNER**q)
    b = 229 / 70 - kval * INNER**q
    move = (row["linear"] + long * row["long"]) if q == 1 else (row["root"] + long * row["rootlong"])
    move += (initial - 1) * long * row["entry"] ** q
    return (
        row["stops"] * b
        + rho * kval * move
        + row["add_time"] * extra
        + up * row["zup"]
        + down * row["zdown"]
        + tilt * row["tilt"]
    )


REF = components(A)
STRESS = [
    {},
    dict(rho=1.0, long=0.90, initial=0.65, extra=0.75),
    dict(rho=1.25, long=1.20, up=0.4, down=0.15, tilt=0.01, initial=1.5, extra=1.25),
    dict(rho=1.15, long=1.10, up=0.9, down=0.3, initial=1.4, extra=1.25),
]


def energy(row):
    scenarios = [100 * motion(row, q, **s) / motion(REF, q, **s) for s in STRESS for q in (0.5, 1)]
    return dict(
        root_pct=scenarios[0],
        linear_pct=scenarios[1],
        cost=max(scenarios[:2]),
        stress_lo=min(scenarios),
        stress_hi=max(scenarios),
    )


def desc(r):
    c = components(r)
    return dict(id=r.code, family=r.family, turns=len(r.turns), n=r.n, **c, **energy(c))


