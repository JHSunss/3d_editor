"""Deterministic camera partition, isolated from the LeGS optimizer's random streams."""
import hashlib, json
from pathlib import Path
import numpy as np


def panels(grid, step):
    assert 3100 <= step <= 14900 and step % 100 == 0
    i = step // 100 - 31
    score = []
    guard = []
    for r, g in enumerate(grid):
        n = len(g)
        offset = (i * 7 + 3 * r) % n
        x = [g[(offset + j * n // 8) % n] for j in range(8)]
        # Two opposing guard positions. Rotate which azimuths are withheld.
        for j, k in enumerate(x):
            (guard if (j + r + i) % 4 == 1 else score).append(k)
    assert len(score) == 24 and len(guard) == 8 and len(set(score + guard)) == 32
    return score, guard


def record(path, rec):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("a", encoding="utf8") as f:
        print(json.dumps(rec, allow_nan=False, separators=(",", ":")), file=f, flush=True)


def save(path, rec):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".pending")
    tmp.write_text(json.dumps(rec, indent=1, allow_nan=False) + "\n", encoding="utf8")
    tmp.replace(path)


def digest(f):
    h = hashlib.sha256()
    with Path(f).open("rb") as b:
        for piece in iter(lambda: b.read(4194304), b""):
            h.update(piece)
    return h.hexdigest()


def decide(scores, eligible_count):
    """scores shape (4 rings x 6 images, parents, 9 candidates, 3 metrics).
    Codes 0..7 split layouts, 8 clone, 9 keep. Layout 0 is the exact actor proposal.
    Any deviation requires evidence against the unmodified policy action.
    """
    x = np.asarray(scores, dtype=np.float64)
    assert x.shape[0] == 24 and x.shape[2:] == (9, 3) and np.isfinite(x).all()
    n = x.shape[1]
    j = np.arange(n)
    d = x[..., 0]
    e = x[..., 1]
    mass = x[..., 2]
    total = d.sum(0)
    sse = e.sum(0)
    support = mass > 0.005
    rank = total - np.maximum(0, d.max(0))
    stronger = (d.reshape(4, 6, n, 9).sum(1) > 1e-5).sum(0)
    delta = d - d[:, :, :1]
    relative = delta.sum(0) - np.maximum(0, delta.max(0))
    # Keep the nominal layout on insufficient information. The competition includes no edit.
    ok = (support.sum(0) >= 3) & (stronger >= 2) & (rank > 1e-5) & (sse > 1e-5)
    ok &= (relative > 1e-5) & (sse >= sse[:, :1] - 1e-6) & (rank > np.maximum(rank[:, :1], 0) + 1e-5)
    top = np.where(ok, rank, -np.inf).argmax(1)
    decision = np.where(ok.any(1), top, 0)
    # Conservatively defer only well-supported harmful proposals. Never add more than v1.
    mask = (total.max(1) < -0.01) & (sse.max(1) < -1e-5) & (support.sum(0).min(1) >= 4)
    mask &= (d.reshape(4, 6, n, 9).sum(1) < -1e-5).sum(0).min(1) >= 2
    order = np.flatnonzero(mask)
    keep = order[np.argsort(total[order, 0], kind="stable")[: min(n // 8, eligible_count // 100)]]
    decision[keep] = 9
    # Net gains on the panel of isolated edits. The final gate uses a separate joint render.
    select = np.minimum(decision, 8)
    change = decision != 0
    chosen = np.where(decision == 9, 0, total[j, select])
    out = dict(
        n_scored=n,
        policy_gain=float(total[:, 0].sum()),
        chosen_gain=float(chosen.sum()),
        changed=int(change.sum()),
        new_split=int(((decision > 0) & (decision < 8)).sum()),
        clone=int((decision == 8).sum()),
        defer=int((decision == 9).sum()),
        positive_options=int(ok.any(1).sum()),
        layout_hist=np.bincount(decision, minlength=10).tolist(),
        changed_gain=float((chosen - total[:, 0])[change].sum()),
        approved_vs_keep=float(chosen[change].sum()),
    )
    assert (
        out["changed"] == out["new_split"] + out["clone"] + out["defer"] and out["changed_gain"] >= -1e-4
    )
    return decision, out


def guard_rule(measures):
    m = np.asarray(measures, dtype=np.float64)
    assert m.shape == (8, 2) and np.isfinite(m).all()
    gain, sse = m.sum(0)
    rings = m[:, 0].reshape(4, 2).sum(1)
    # Reject improvements supported by only one angle or one ring.
    pass_gate = bool(
        gain > 1e-5
        and sse > 1e-5
        and (m[:, 0] > 1e-6).sum() >= 4
        and (rings > 0).sum() >= 2
        and gain - m[:, 0].max() > 0
    )
    return dict(
        accepted=pass_gate,
        guard_sum=float(gain),
        guard_sse=float(sse),
        guard_views=int((m[:, 0] > 1e-6).sum()),
        guard_rings=rings.tolist(),
        guard_scores=m.tolist(),
    )
