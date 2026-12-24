"""LGR4. Policy action 2 proposes a split. This operator chooses its child layout before
the optimizer receives it. The PPO transition always retains the original policy draw."""
from pathlib import Path
import time
import torch
from ..panel import panels, decide, guard_rule, record, save
from . import mv_render as mr

LIMIT = 4096


def apply_decisions(clone, split, layout, take, variants, decision):
    dev = split.device
    pick = torch.as_tensor(decision, dtype=torch.long, device=dev)
    assert pick.shape == take.shape
    mask = torch.ones(len(split), device=dev, dtype=torch.bool)
    mask[take[pick >= 8]] = False
    new_clone = split[take[pick == 8]]
    out_clone = torch.cat([clone, new_clone])
    next_xyz = layout.clone()
    chosen = (pick > 0) & (pick < 8)
    next_xyz[take[chosen]] = variants[chosen, pick[chosen]]
    return out_clone, split[mask], next_xyz[mask]


class Selector:
    def __init__(self, cameras, plan, output):
        plan.require_panel()
        self.cams = {plan.number(c): c for c in cameras}
        self.groups = plan.pool
        self.native, self.fn = mr.load_runtime()
        self.root = Path(output)
        self.path = self.root / "v4_proposals.jsonl"

    def select(self, g, iteration, clone, split, deleted, default, rot, opacity, grad, absgrad, opt):
        # Do not move training RNG by drawing alternative candidates.
        if iteration < 3100:
            return clone, split, default
        now = time.monotonic()
        assert iteration % 100 == 0 and iteration < 15000 and g.active_sh_degree == 3
        assert not opt.random_background and abs(opt.mult - 0.5) < 1.0e-8
        assert not torch.is_grad_enabled()
        start_rng = torch.cuda.get_rng_state()
        score_ids, guard_ids = panels(self.groups, iteration)
        row = dict(
            step=iteration,
            actor_clone=len(clone),
            actor_split=len(split),
            actor_delete=len(deleted),
            panel=score_ids,
            guards=guard_ids,
            total_before=len(g.get_xyz),
        )
        # Same rule over the entire scene. Do not read the validation images or the evaluation masks.
        scale = g.max_radii2D[split]
        mag = torch.maximum(
            torch.linalg.vector_norm(grad[split], dim=-1) / opt.grad_thresh,
            torch.linalg.vector_norm(absgrad[split], dim=-1) / opt.grad_abs_thresh,
        )
        conf = opacity[split]
        ok = (scale >= 2) & (scale <= 40) & (conf >= 0.025) & torch.isfinite(mag)
        rank = torch.log1p(mag) * (conf + 0.05).sqrt()
        valid = torch.where(ok)[0]
        take = valid[torch.topk(rank[valid], min(len(valid), LIMIT), sorted=True).indices]

        def finish(accepted, cl=clone, sp=split, xy=default):
            assert torch.equal(start_rng, torch.cuda.get_rng_state())
            assert xy.shape == (len(sp), 2, 3)
            row.update(
                accepted=bool(accepted),
                actual_clone=len(cl),
                actual_split=len(sp),
                committed=int(row.get("changed", 0) if accepted else 0),
                added=len(cl) + len(sp),
                deferred=len(clone) + len(split) - len(cl) - len(sp),
                elapsed_s=round(time.monotonic() - now, 5),
            )
            assert row["deferred"] == (row.get("defer", 0) if accepted else 0)
            row["expected_after"] = row["total_before"] + row["added"] - len(deleted)
            self.expected = row["expected_after"]
            record(self.path, row)
            print(
                "MV4",
                iteration,
                len(take),
                row["committed"],
                "joint",
                round(row.get("guard_sum", 0.0), 3),
                row.get("guard_views", 0),
                row["accepted"],
                row["elapsed_s"],
                flush=True,
            )
            return cl, sp, xy

        row.update(eligible=len(valid), n_scored=len(take))
        if not len(take):
            return finish(False)
        parent = split[take]
        pc = mr.package(g)
        extra, variants = mr.options(pc, parent, default[take], rot[take], iteration)
        assert torch.equal(variants[:, 0], default[take])
        inv = torch.full((len(pc[0]),), -1, device=split.device, dtype=torch.int32)
        inv[parent] = torch.arange(len(parent), device=split.device, dtype=torch.int32)
        results = []
        tile_counts = []
        errs = []
        checks = []
        qa = []
        for vi, key in enumerate(score_ids):
            cam = self.cams[key]
            gt = cam.original_image.cuda().contiguous()
            rgb = (gt.permute(1, 2, 0).contiguous() * 255).round().byte()
            v = mr.project(self.native, cam, pc)
            alt = mr.project(self.native, cam, extra)
            arr, err, rc, count = mr.score(self.fn, v, alt, parent, inv, rgb)
            results.append(arr)
            errs.append(err)
            checks.append(rc)
            tile_counts.append(count)
            # Compare isolated virtual results against full-scene native renders at startup and two later stages.
            if iteration in (3100, 7100, 12500) and vi in (0, 12) and count:
                assert float((rgb.permute(2, 0, 1).float() / 255 - gt).abs().max()) < 2.0e-6
                for action in [0, 3, 7, 8]:
                    j = int(arr[:, action, 2].argmax())
                    pred = mr.project(
                        self.native, cam, mr.single_edit(pc, extra, parent, j, action), details=False
                    )
                    actual = mr.diff(v.img, pred, gt)
                    impact = (v.img.clamp(0, 1) - pred.clamp(0, 1)).abs().sum() / 3
                    native = torch.cat((actual, impact[None]))
                    deviation = float((native - arr[j, action]).abs().max())
                    qa.append(
                        dict(
                            camera=key,
                            pick=j,
                            option=action,
                            actual=native.tolist(),
                            estimate=arr[j, action].tolist(),
                            error=deviation,
                        )
                    )
                    if deviation > 0.0005 + 0.001 * float(impact):
                        save(self.root / "qa" / ("check_failure_%d.json" % iteration), qa)
                        raise RuntimeError("Isolated projection disagrees with native RGB")
                    del pred
            del v, alt, rgb, gt
        scores = torch.stack(results).cpu().numpy()
        row.update(
            base_error=float(torch.stack(errs).max()),
            max_tiles=max(tile_counts),
            total_tiles=sum(tile_counts),
        )
        assert row["base_error"] < 0.0005 and not torch.stack(checks).any().item()
        if qa:
            save(self.root / "qa" / ("spot_%d.json" % iteration), qa)
        decision, edits = decide(scores, len(split))
        row.update(edits)
        use = apply_decisions(clone, split, default, take, variants, decision)
        del inv, extra, variants, results
        if not row["changed"]:
            return finish(False)
        # Compare both complete proposed clouds with matching clone and deletion sets before committing.
        base = mr.proposed(pc, clone, split, deleted, default)
        alt = mr.proposed(pc, use[0], use[1], deleted, use[2])
        del pc
        values = []
        for key in guard_ids:
            cam = self.cams[key]
            gt = cam.original_image.cuda()
            ref = mr.project(self.native, cam, base, details=False)
            mod = mr.project(self.native, cam, alt, details=False)
            values.append(mr.diff(ref, mod, gt))
            del gt, ref, mod
        row.update(guard_rule(torch.stack(values).cpu().numpy()))
        del base, alt
        return finish(True, *use) if row["accepted"] else finish(False)
