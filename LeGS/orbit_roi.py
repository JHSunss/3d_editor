"""v1 admission, shared by all methods. No held-out image or evaluation mask."""
from pathlib import Path
import json
import numpy as np
import torch
from geometry import capture_box, json_write


def ramp(x):
    y = x.clamp(0.0, 1.0)
    return y * y * (3.0 - 2.0 * y)


def strength(xyz, center, axes, half):
    # 1 throughout the inner part of the box, tapered continuously at its edges.
    local = (((xyz - center) @ axes.T) / half).abs()
    xy = local[:, :2].amax(dim=1)
    return ramp((1.0 - xy) / 0.40) * ramp((1.0 - local[:, 2]) / 0.10)


def multi(bits):
    return (bits & (bits - 1)) != 0


def temperature(step):
    t = min(1.0, max(0.0, (step - 3000) / 4000))
    return t * t * (3.0 - 2.0 * t)


class OrbitROI:
    def __init__(self, dataset, cameras, plan):
        self.folder = Path(dataset.model_path)
        self.log = self.folder / "roi_events.jsonl"
        if self.log.exists():
            raise FileExistsError(self.log)
        ordered = sorted(cameras, key=lambda v: v.image_name)
        names = [v.image_name for v in ordered]
        if names != sorted(plan.by_name) or len(names) != len(set(names)):
            raise ValueError("Training views do not match the frozen plan")
        self.bits = {n: 1 << plan.by_name[n]["group"] for n in names}
        self.group_count = len(plan.groups)
        self.centers = (
            torch.stack([v.camera_center for v in ordered]).detach().cpu().numpy().astype(np.float64)
        )
        self.gps = np.asarray([plan.by_name[n]["enu"] for n in names], dtype=np.float64)
        self.box = None
        self.seen = None
        self.pending = None
        print("ROI train cameras", len(names), "GPS shape", self.gps.shape)

    @torch.no_grad()
    def refresh(self, xyz, step):
        if step not in (3000, 7000):
            return
        box = capture_box(xyz, self.centers, self.gps)
        assert 0 < box["scale"] and np.all(box["half_world"] > 0)
        box.update(
            n_train=len(self.bits),
            step=step,
            n_points=len(xyz),
            xy_ratio=0.5,
            gamma=0.5,
            source="own training centres after density control and training EXIF only",
        )
        self.box = [
            torch.as_tensor(box[k], device=xyz.device, dtype=xyz.dtype)
            for k in ("center_world", "world_to_local", "half_world")
        ]
        json_write(self.folder / f"roi_box_{step}.json", box)
        print("ROI refreshed", step, "widths", box["half_world"] * 2 * box["scale"])

    @torch.no_grad()
    def begin(self, xyz):
        if self.box is not None:
            assert self.pending is None and self.seen is None
            self.seen = torch.zeros(xyz.shape[0], device=xyz.device, dtype=torch.uint8)

    @torch.no_grad()
    def observe(self, name, weights):
        if self.seen is not None:
            assert weights.numel() == self.seen.numel()
            self.seen.bitwise_or_((weights.reshape(-1) > 0).to(torch.uint8) * self.bits[name])

    @torch.no_grad()
    def propose(self, xyz, g, ga, opacity, eligible, prunable, visible, cut, args, step):
        if self.box is None:
            return eligible, prunable
        assert self.pending is None and self.seen is not None and visible is not None
        assert args.use_prune_estimator and step > 3000 and step < 15000
        assert xyz.shape[0] == self.seen.numel() == opacity.numel() == eligible.numel()
        q = strength(xyz, *self.box)
        paired = multi(self.seen)
        self.seen = None
        use = (q > 0) & paired & visible
        s = temperature(step)
        w = q * use.to(q.dtype) * s
        # Give supported pixels a chance to reach the existing policy. Never force a split.
        ng = torch.linalg.vector_norm(g, dim=-1)
        na = torch.linalg.vector_norm(ga, dim=-1)
        attainable = (ng * (1 + w) >= args.grad_thresh) | (na * (1 + w) >= args.grad_abs_thresh)
        neweligible = eligible | (use & attainable)
        # Redirect some faint, corroborated tower points away from early deletion.
        # The four standard late global opacity cleanups remain untouched.
        newprunable = prunable & (~use | (opacity < cut * (1 - 0.5 * w)))
        boosted = neweligible & (~eligible) & (~newprunable)
        shield = prunable & (~newprunable)
        self.pending = (step, s, q > 0, use, boosted, shield)
        return neweligible, newprunable

    @torch.no_grad()
    def trace(self, action):
        if self.pending is None:
            return
        step, s, inside, use, boosted, shield = self.pending
        self.pending = None
        grow = (action == 1) | (action == 2)
        deleted = action == 3
        bad = (boosted | shield) & ~use
        counts = [
            inside,
            use,
            boosted,
            shield,
            grow,
            grow & inside,
            grow & boosted,
            boosted & (action == 1),
            boosted & (action == 2),
            deleted,
            deleted & inside,
            shield & deleted,
            bad,
        ]
        keys = [
            "inside",
            "supported",
            "extra_gradient",
            "shielded",
            "growth",
            "growth_inside",
            "extra_growth",
            "extra_clone",
            "extra_split",
            "pruned",
            "pruned_inside",
            "invalid_delete",
            "outside_change",
        ]
        values = torch.stack([v.sum() for v in counts]).cpu().tolist()
        rec = dict(step=int(step), ramp=s, total=len(action), **dict(zip(keys, values)))
        assert rec["invalid_delete"] == rec["outside_change"] == 0
        assert rec["extra_clone"] + rec["extra_split"] == rec["extra_growth"]
        with self.log.open("a") as f:
            print(json.dumps(rec), file=f)
        if step % 2000 == 0 or step in (3100, 7000, 14900):
            print("ROI event", rec)
