"""ROI v2: change sensitivity feedback, keep the original 11-D policy input.
A frozen soft coverage map is generated from the current training model on
exactly the ten views already selected by LeGS. No test mask or RGB label.
"""
import json
from pathlib import Path
import torch
from orbit_roi import strength, temperature
from gaussian_renderer import render_fastgs

# At full warmup, a fully supported foreground pixel weighs 3x a background pixel.
# Normalize each training view independently so that its mean weight remains 1.
MAX_EXTRA = 2.0


def normalized_map(coverage, ramp):
    coverage = coverage.detach().clamp(0.0, 1.0).float()
    w = 1.0 + (MAX_EXTRA * ramp) * coverage
    return (w / w.mean()).contiguous()


class FrozenReward:
    def __init__(self, folder):
        self.path = Path(folder) / "roi_rewards.jsonl"
        if self.path.exists():
            raise FileExistsError(self.path)
        self.maps = None
        self.step = None
        self.active = False

    @torch.no_grad()
    def prepare(self, step, views, pc, pipe, bg, opt):
        assert self.step is None and self.maps is None
        assert opt.delay_iter_for_reward == 50 and opt.densification_interval == 100
        self.step = int(step)
        self.names = [v.image_name for v in views]
        assert len(self.names) == len(set(self.names)) == 10
        self.active = pc.orbit_roi.box is not None and temperature(step) > 0
        if not self.active:
            assert step <= 3000
            return
        q = strength(pc.get_xyz, *pc.orbit_roi.box)
        colors = q[:, None].expand(-1, 3).contiguous()
        self.maps = {}
        self.versions = {}
        self.reused = 0
        self.lookups = 0
        stats = []
        black = torch.zeros_like(bg)
        for cam in views:
            # Re-use front-to-back occlusion and projected covariance. A single
            # white-box silhouette would incorrectly count occluded background.
            footprint = render_fastgs(cam, pc, pipe, black, opt.mult, override_color=colors)["render"][0]
            w = normalized_map(footprint, temperature(step))
            assert not w.requires_grad and w.shape == (int(cam.image_height), int(cam.image_width))
            self.maps[cam.image_name] = w
            self.versions[cam.image_name] = (w.data_ptr(), w._version)
            stats.append(torch.stack([footprint.mean(), w.amin(), w.amax(), w.mean(), w.std()]))
        self.stats = torch.stack(stats)

    def mask(self, cam, after):
        if not self.active:
            return None
        k = cam.image_name
        j = self.reused if after else self.lookups
        assert self.names[j] == k
        w = self.maps[k]
        assert self.versions[k] == (w.data_ptr(), w._version)
        if after:
            self.reused += 1
        else:
            self.lookups += 1
        return w

    @torch.no_grad()
    def finish(self, iteration, valid, raw_post, raw_pre, new_post, new_pre):
        assert iteration == self.step + 50
        if self.active:
            assert self.reused == self.lookups == len(self.maps) == 10
            s = self.stats
            r0 = raw_post[valid] - raw_pre[valid]
            r1 = new_post[valid] - new_pre[valid]
            assert r1.numel() > 1
            delta = (r1 - r0).abs()
            # Inspect whether PPO's reward normalization cancels the intervention.
            z0 = (r0 - r0.mean()) / (r0.std() + 1e-6)
            z1 = (r1 - r1.mean()) / (r1.std() + 1e-6)
            values = (
                torch.stack(
                    [
                        s[:, 0].mean(),
                        s[:, 1].amin(),
                        s[:, 2].amax(),
                        (s[:, 3] - 1.0).abs().max(),
                        s[:, 4].mean(),
                        r0.abs().mean(),
                        r1.abs().mean(),
                        delta.mean(),
                        (z1 - z0).abs().mean(),
                        (r0.abs() > 1e-7).float().mean(),
                        (delta > 1e-7).float().mean(),
                    ]
                )
                .cpu()
                .tolist()
            )
            kv = dict(
                zip(
                    [
                        "soft_fraction",
                        "min_weight",
                        "max_weight",
                        "max_mean_error",
                        "weight_std",
                        "raw_abs_mean",
                        "weighted_abs_mean",
                        "raw_change_mae",
                        "normalized_change_mae",
                        "raw_nonzero_fraction",
                        "changed_fraction",
                    ],
                    values,
                )
            )
            row = dict(
                step=self.step,
                eval_step=int(iteration),
                ramp=temperature(self.step),
                views=self.lookups,
                reused=self.reused,
                valid_count=r1.numel(),
                **kv,
            )
            assert 0.32 < kv["min_weight"] <= 1.0001 and 0.9999 <= kv["max_weight"] <= 3.001
            assert kv["max_mean_error"] < 1e-4
            with self.path.open("a", encoding="utf-8") as f:
                print(json.dumps(row, allow_nan=False), file=f)
            if self.step in (3100, 5000, 7000, 7100, 10000, 12500, 14900):
                print("ROI reward diagnostic", row)
            self.maps = None
            self.versions = None
            self.stats = None
        self.step = None
        self.active = False
