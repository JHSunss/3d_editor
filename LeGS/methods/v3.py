"""LGR3. Redistribute part of the visible tower reward within the tower.
The 11-D state, RGB objective, decision heads and v1 admission rule are unchanged."""
from pathlib import Path
import json, torch
from orbit_roi import temperature
from .difficulty import measure, project, weights, summary_map, inherit


class FrozenReward:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.path = self.folder / "roi_rewards.jsonl"
        self.ema = None
        self.active = False
        self.maps = None
        self.step = None

    @torch.no_grad()
    def prepare(self, step, views, pc, pipe, bg, opt):
        assert opt.delay_iter_for_reward == 50 and opt.densification_interval == 100
        assert self.maps is None and self.step is None
        self.step = int(step)
        self.names = [v.image_name for v in views]
        assert len(self.names) == len(set(self.names)) == 10
        self.active = pc.orbit_roi.box is not None and temperature(step) > 0
        if not self.active:
            assert step <= 3000
            return
        attrs, self.ema, errors, self.stat = measure(views, pc, pipe, bg, opt, self.ema)
        self.maps = {}
        self.latest = {}
        self.lookups = self.reused = 0
        stats = []
        for i, cam in enumerate(views):
            k = cam.image_name
            s, h, q = project(cam, attrs, pc, pipe, bg, opt)
            local = errors.pop(k)
            w = weights(s, h, local, temperature(step))
            stats.append(summary_map(s, h, local, w))
            self.maps[k] = w
            self.latest[k] = (w.data_ptr(), w._version)
        self.maps_stat = torch.stack(stats)

    def mask(self, cam, after):
        if not self.active:
            return None
        n = self.reused if after else self.lookups
        k = cam.image_name
        assert k == self.names[n]
        w = self.maps[k]
        assert self.latest[k] == (w.data_ptr(), w._version)
        if after:
            self.reused += 1
        else:
            self.lookups += 1
        return w

    @torch.no_grad()
    def finish(self, iteration, valid, raw_post, raw_pre, new_post, new_pre, parent):
        assert iteration == self.step + 50
        if self.active:
            assert self.reused == self.lookups == len(self.maps) == 10
            s = self.maps_stat
            t0 = raw_post[valid] - raw_pre[valid]
            t1 = new_post[valid] - new_pre[valid]
            assert t0.numel() > 1
            z0 = (t0 - t0.mean()) / (t0.std() + 1.0e-6)
            z1 = (t1 - t1.mean()) / (t1.std() + 1.0e-6)
            vals = torch.stack(
                [
                    s[:, 0].mean(),
                    s[:, 1].amin(),
                    s[:, 2].amax(),
                    s[:, 3].amax(),
                    s[:, 4].mean(),
                    s[:, 5].mean(),
                    s[:, 6].amax(),
                    s[:, 7].mean(),
                    s[:, 8].mean(),
                    s[:, 9].mean(),
                    t0.abs().mean(),
                    t1.abs().mean(),
                    (t1 - t0).abs().mean(),
                    (z1 - z0).abs().mean(),
                    (t0.abs() > 1e-7).float().mean(),
                    ((t1 - t0).abs() > 1e-7).float().mean(),
                ]
            )
            data = torch.cat([vals, self.stat]).cpu().tolist()
            fields = [
                "soft_fraction",
                "min_weight",
                "max_weight",
                "max_mean_error",
                "weight_std",
                "moved_fraction",
                "max_budget_error",
                "mean_prior",
                "boosted_detail",
                "base_detail",
                "raw_abs_mean",
                "weighted_abs_mean",
                "raw_change_mae",
                "normalized_change_mae",
                "raw_nonzero_fraction",
                "changed_fraction",
                "in_box",
                "cross_supported",
                "mean_persistence",
                "mean_strongest",
            ]
            row = dict(
                step=self.step,
                eval_step=iteration,
                ramp=temperature(self.step),
                views=self.lookups,
                reused=self.reused,
                valid_count=t0.numel(),
                train_views=self.names,
                **dict(zip(fields, data)),
            )
            assert (
                len(data) == len(fields)
                and 0.49999 <= row["min_weight"] <= 1.0001
                and 0.9999 <= row["max_weight"] <= 3.0001
            )
            assert row["max_mean_error"] < 1e-5 and row["max_budget_error"] < 1e-4
            with self.path.open("a") as f:
                print(json.dumps(row, allow_nan=False), file=f)
            self.ema = inherit(self.ema, parent) if self.step < 14900 else None
            if self.step in (3100, 5000, 7000, 7100, 10000, 12500, 14900):
                print(
                    "V3",
                    self.step,
                    "reassigned",
                    row["moved_fraction"],
                    "normalized change",
                    row["normalized_change_mae"],
                    "budget drift",
                    row["max_budget_error"],
                    flush=True,
                )
            self.maps = None
            self.latest = None
            self.maps_stat = None
            self.stat = None
        self.active = False
        self.step = None
