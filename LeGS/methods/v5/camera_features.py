"""Estimate view-dependent, occlusion-aware evidence from training pixels.
The inherited negative map channel integrates T*alpha times the supplied positive magnitude.
Neither this call nor the view planner changes model parameters, rewards or optimizer state."""
import math, random, time
import torch
from torch.nn import functional as F
import numpy as np
from ..v4 import mv_render as mr
from ..panel import save
from orbit_roi import strength
from .camera_plan import GRID, choose


def sharp(im):
    lum = 0.299 * im[0] + 0.587 * im[1] + 0.114 * im[2]
    dx = F.pad((lum[:, 2:] - lum[:, :-2]).abs() * 0.5, (1, 1, 0, 0))
    dy = F.pad((lum[2:, :] - lum[:-2, :]).abs() * 0.5, (0, 0, 1, 1))
    avg = F.avg_pool2d(lum[None, None], 3, 1, 1, count_include_pad=False)[0, 0]
    high = (lum - avg).abs()
    g = (dx.square() + dy.square()).sqrt()
    return (0.25 + 0.50 * g / (g + 0.06) + 0.25 * high / (high + 0.035)).contiguous()


def measure(native, camera, pc, gt, pix):
    xyz, dc, sh, o, sz, r = pc
    empty = torch.empty(0, device="cuda")
    out = native.rasterize_gaussians(
        torch.zeros(3, device="cuda"),
        xyz,
        empty,
        o,
        sz,
        r,
        1.0,
        empty,
        (-pix).contiguous(),
        camera.world_view_transform,
        camera.full_proj_transform,
        math.tan(camera.FoVx * 0.5),
        math.tan(camera.FoVy * 0.5),
        camera.image_height,
        camera.image_width,
        dc,
        sh,
        3,
        camera.camera_center,
        0.5,
        False,
        False,
        True,
        gt,
    )
    return out[10], out[9]


@torch.no_grad()
def prepare_epoch(epoch, monitor, g):
    assert epoch in (3050, 7050, 14950)
    t = time.monotonic()
    pc = mr.package(g)
    native = monitor.native
    center, axis, half = g.orbit_roi.box
    q = strength(pc[0], center, axis, half)
    wh = torch.where(q > 0)[0]
    soft = q[wh].contiguous()
    if len(wh) <= 1000:
        raise ValueError("Too few active ROI Gaussians for v5")
    n = int(np.prod(GRID))
    coord = ((pc[0][wh] - center) @ axis.T) / half
    ix = ((0.5 * coord + 0.5) * torch.tensor(GRID, device="cuda")).long()
    ix = ix.clamp_min_(0).minimum(torch.tensor(GRID, device="cuda") - 1)
    index = ix[:, 0] * (GRID[1] * GRID[2]) + ix[:, 1] * GRID[2] + ix[:, 2]
    points = (np.column_stack(np.unravel_index(np.arange(n), GRID)) + 0.5) / np.asarray(GRID) * 2 - 1
    points *= half.detach().cpu().numpy()
    rows = []
    directions = []
    qa = []
    saved = random.getstate()
    rnd = torch.cuda.get_rng_state()
    r_cpu = torch.get_rng_state()
    ids = sorted(set(monitor.cams) - monitor.plan.probes)
    for j, k in enumerate(ids):
        cam = monitor.cams[k]
        gt = cam.original_image.cuda().contiguous()
        assert gt.shape == (3, cam.image_height, cam.image_width)
        pix = sharp(gt)
        area, detail = measure(native, cam, pc, gt, pix)
        assert area.numel() == detail.numel() == len(pc[0])
        vals = torch.stack([area.view(-1)[wh], detail.view(-1)[wh]]) * soft[None, :]
        accum = torch.zeros((2, n), device="cuda", dtype=torch.float32)
        accum.index_add_(1, index, vals)
        rows.append(accum.cpu())
        cen = ((cam.camera_center - center) @ axis.T).detach().cpu().numpy()
        ray = cen[None, :] - points
        phi = (np.arctan2(ray[:, 1], ray[:, 0]) % (2 * np.pi)) / (2 * np.pi) * 8
        angle = np.rad2deg(np.arctan2(ray[:, 2], np.hypot(ray[:, 0], ray[:, 1])))
        bins = np.floor(phi).astype(int) % 8 + 8 * np.digitize(angle, [-20, 20])
        directions.append(bins.astype("uint8"))
        if j in (0, 26, 52, 77):
            color = q[:, None].expand(-1, 3).contiguous()
            vis = mr.project(native, cam, pc, colors=color, details=False)[0]
            expected = torch.stack([vis.double().sum(), (vis * pix).double().sum()])
            check = (accum.double().sum(1) - expected).abs() / expected.clamp_min(1.0)
            qa.append(
                dict(
                    camera=k,
                    native=expected.cpu().tolist(),
                    pool=accum.double().sum(1).cpu().tolist(),
                    relative=check.cpu().tolist(),
                )
            )
            assert float(check.max()) < 0.003, qa[-1]
            del color, vis, expected, check
        del area, detail, vals, gt, pix
    raw = torch.stack(rows).numpy()
    direction = np.stack(directions)
    assert np.min(raw[:, 1] - raw[:, 0] * 0.249) > -0.05
    plan = choose(epoch, ids, raw[:, 0], raw[:, 1], direction, monitor.plan)
    assert (
        random.getstate() == saved
        and torch.equal(rnd, torch.cuda.get_rng_state())
        and torch.equal(r_cpu, torch.get_rng_state())
    )
    plan.update(checks=qa, seconds=time.monotonic() - t, source_points=len(pc[0]), active_points=len(wh))
    save(monitor.root / ("schedule_%d.json" % epoch), plan)
    print(
        "CAMERA PLAN",
        epoch,
        plan["common"],
        plan["audits"]["B"]["ring_counts"],
        plan["audits"]["C"]["ring_counts"],
        round(plan["seconds"], 3),
        flush=True,
    )
    return plan
