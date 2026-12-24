"""View selection from per-cell evidence only. No labels or test image selection."""
import numpy as np

GRID = (10, 10, 20)
BIN_COUNT = 24
BUDGET = 25


def normalize(v):
    return v / max(float(np.max(v)), 1e-15)


def choose(epoch, ids, area, detail, direction, plan):
    ids = np.asarray(ids, dtype=int)
    rr = np.array([plan.group_by_id[int(i)] for i in ids])
    if len(ids) != len(set(ids)) or set(ids) != set().union(*plan.pool):
        raise ValueError("Extra sampling must use exactly the frozen training pool")
    PROBE = sorted(plan.probes)
    n = int(np.prod(GRID))
    assert area.shape == detail.shape == direction.shape == (len(ids), n)
    assert np.isfinite(area).all() and np.isfinite(detail).all()
    assert (direction >= 0).all() and (direction < BIN_COUNT).all()
    assert (area >= 0).all() and (detail >= 0).all() and np.all(detail <= (area + 1e-3) * 1.001)
    # B: sum of actual visible projected contribution weighted by local detail of the photograph.
    value = detail.sum(1, dtype=np.float64)
    best = np.argsort(-value, kind="stable")[:BUDGET]
    signal = area.sum(0) > 24
    signal &= (area > 1.0).sum(0) >= 2
    if signal.sum() < 8:
        raise ValueError("Not enough jointly visible ROI cells for v5")
    info = detail[:, signal].astype("f8")
    # Robust scale for each 3-D cell. Avoid treating 1-pixel specks as high-priority targets.
    scale = np.maximum(np.quantile(info, 0.95, axis=0), 4.0)
    rel = np.minimum(1, info / scale)
    weight = np.sqrt(np.minimum(scale, np.quantile(scale, 0.95)))
    sectors = direction[:, signal].astype(int)
    baseline = normalize(value)
    cell = np.arange(len(weight))

    def totals(selected):
        total = np.zeros(len(weight))
        seen = np.zeros((BIN_COUNT, len(weight)))
        for j in selected:
            total += rel[j]
            seen[sectors[j], cell] += rel[j]
        return total, seen

    def audit(sel):
        total, seen = totals(sel)
        multi = (seen >= 0.2).sum(0) >= 2
        return dict(
            unique=len(set(int(i) for i in sel)),
            ring_counts=np.bincount(rr[sel], minlength=4).tolist(),
            raw_mass=float(area[sel].sum(dtype="f8")),
            detail_mass=float(value[sel].sum()),
            covered_cells=int((total >= 0.2).sum()),
            multicells=int(multi.sum()),
            sector_pairs=int((seen >= 0.2).sum()),
            weighted_multi=float(np.average(multi, weights=weight)),
        )

    # C, D: marginal visible detail and additional directional coverage. Same set, different order.
    prior = []
    marginal = []
    for rank in range(BUDGET):
        total, seen = totals(prior)
        local = (1 - np.exp(-rel)) * weight
        novel = (local * np.exp(-total)).sum(1)
        angular = (local * np.exp(-seen[sectors, cell[None, :]])).sum(1)
        allowed = np.ones(len(ids), bool)
        allowed[prior] = False
        counts = np.bincount(rr[prior], minlength=4)
        # At least 3 per ring for four groups, at most 9. Never use camera IDs as quality labels.
        allowed &= counts[rr] < 9
        if np.maximum(3 - counts, 0).sum() >= BUDGET - rank:
            allowed &= counts[rr] < 3
        assert allowed.any()

        def unit(v):
            return v / max(1.0e-9, float(v[allowed].max()))

        score = 0.30 * baseline + 0.40 * unit(novel) + 0.30 * unit(angular)
        j = int(np.argmax(np.where(allowed, score, -np.inf)))
        prior.append(j)
        marginal.append(
            dict(
                position=rank + 1,
                id=int(ids[j]),
                score=float(score[j]),
                area=float(baseline[j]),
                cell_gain=float(novel[j]),
                angle_gain=float(angular[j]),
            )
        )
    b = ids[best].tolist()
    c = ids[prior].tolist()
    assert len(b) == len(c) == BUDGET and len(set(c)) == BUDGET
    assert min(np.bincount(rr[prior], minlength=4)) >= 3
    return dict(
        epoch=int(epoch),
        exclude=PROBE,
        arms={"B": b, "C": c, "D": c.copy()},
        common=len(set(b) & set(c)),
        grid=list(GRID),
        active_cells=int(signal.sum()),
        audits={"B": audit(best), "C": audit(prior), "D": audit(prior)},
        order=marginal,
        values=[
            dict(
                id=int(i),
                ring=plan.group_by_id[int(i)] + 1,
                visible=float(area[j].sum(dtype="f8")),
                effective=float(value[j]),
                detail=float(value[j] / max(1.0e-9, area[j].sum(dtype="f8"))),
                cells=int((area[j] > 1.0).sum()),
                b_rank=b.index(i) + 1 if i in b else 0,
                c_rank=c.index(i) + 1 if i in c else 0,
            )
            for j, i in enumerate(ids)
        ],
    )
