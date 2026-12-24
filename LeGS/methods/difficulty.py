"""Training-only projection of persistent edge errors using transmittance and opacity."""
import torch
import torch.nn.functional as F
from gaussian_renderer import render_fastgs
from orbit_roi import strength

MIN_MASS = 0.25
EMA_RATE = 0.35
REALLOCATE = 0.50


def grad_norm(x):
    a = F.pad(x[None, None], (1, 1, 1, 1), mode="replicate")[0, 0]
    return torch.sqrt((a[1:-1, 2:] - a[1:-1, :-2]).square() + (a[2:, 1:-1] - a[:-2, 1:-1]).square())


def luma(x):
    return 0.299 * x[0] + 0.587 * x[1] + 0.114 * x[2]


def residual(pred, gt):
    err = pred.clamp(0, 1) - gt
    rgb = err.abs().mean(0)
    edge = grad_norm(luma(gt))
    miss = grad_norm(luma(err))
    local = torch.sqrt((rgb / (rgb + 0.04)) * (edge / (edge + 0.06)) * (miss / (miss + 0.04)))
    return local.clamp_(0, 1).contiguous(), rgb, edge, miss


def aggregate(mass, acc, prior):
    # Evidence from two different heights is needed for reallocation only.
    ok = mass >= MIN_MASS
    scores = (acc / mass.clamp_min(MIN_MASS)).clamp_(0, 1)
    scores.masked_fill_(~ok, 0)
    top = scores.topk(2, dim=0).values
    second = top[1]
    supported = ok.sum(0) >= 2
    if prior is None:
        prior = torch.zeros_like(second)
    if prior.shape != second.shape:
        raise ValueError("lineage mismatch")
    ema = torch.where(supported, prior.lerp(second, EMA_RATE), prior * 0.90)
    return supported, torch.sqrt(second * ema), ema, top[0]


def inherit(ema, mapping):
    if ema is None:
        return None
    return ema.index_select(0, mapping.reshape(-1).long()).detach()


@torch.no_grad()
def measure(views, pc, pipe, bg, opt, history):
    q = strength(pc.get_xyz, *pc.orbit_roi.box)
    mass = torch.zeros((pc.orbit_roi.group_count, len(q)), device=q.device, dtype=q.dtype)
    acc = torch.zeros_like(mass)
    pixels = {}
    for cam in views:
        i = pc.orbit_roi.bits[cam.image_name].bit_length() - 1
        gt = cam.original_image.to(device=q.device)
        rgb = render_fastgs(cam, pc, pipe, bg, opt.mult)["render"]
        key = cam.image_name
        local, _, _, _ = residual(rgb, gt)
        pixels[key] = local
        aux = render_fastgs(cam, pc, pipe, bg, opt.mult, get_flag=True, metric_map=-local, gt_image=gt)
        mass[i].add_(aux["accum_gs_weight"].reshape(-1))
        acc[i].add_(aux["accum_metric_counts"].reshape(-1))
        del aux, rgb, gt
    supported, h, ema, strongest = aggregate(mass, acc, history)
    z = q * supported.float()
    # R, G and B carry calibrated occupancy, persistent difficulty and full ROI coverage.
    attrs = torch.stack((z, z * h, q), dim=-1).contiguous()
    stat = torch.stack(
        (
            (q > 0).sum(),
            (z > 0).sum(),
            (z * h).sum() / z.sum().clamp_min(1),
            (z * strongest).sum() / z.sum().clamp_min(1),
        )
    )
    return attrs, ema, pixels, stat


@torch.no_grad()
def project(cam, attrs, pc, pipe, bg, opt):
    out = render_fastgs(cam, pc, pipe, torch.zeros_like(bg), opt.mult, override_color=attrs)[
        "render"
    ].clamp_(0, 1)
    return out.unbind(0)


def weights(s, h, local, ramp):
    # Allocate a fixed fraction of the supported-ROI budget; no global ROI bonus.
    # The +.01 floor reduces the effect of very weak or empty residual maps.
    mass = s.sum().clamp_min(1.0e-6)
    raw = h * (0.25 + 0.75 * local)
    rel = (raw / (s.clamp_min(1.0e-6) * (raw.sum() / mass + 0.01))).clamp_(0, 4)
    sel = s * rel
    w = 1.0 + (REALLOCATE * ramp) * (sel - s * (sel.sum() / mass))
    return w.contiguous()


def summary_map(s, h, local, w):
    m = s.sum().clamp_min(1.0e-6)
    gain = w - 1
    return torch.stack(
        (
            s.mean(),
            w.min(),
            w.max(),
            (w.mean() - 1).abs(),
            w.std(),
            gain.clamp_min(0).sum() / m,
            gain.sum().abs() / m,
            h.sum() / m,
            (local * gain).sum() / m,
            (local * s).sum() / m,
        )
    )
