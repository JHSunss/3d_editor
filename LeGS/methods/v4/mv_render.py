"""Native forward-only projections and light-weight, exact per-tile counterfactual re-composition.
The ABI is pinned to the bundled rasterizer. Do not infer offsets with another rasterizer."""
import ctypes as ct
import math
from types import SimpleNamespace as NS
import torch
from runtime import NATIVE

K = 8
A = K + 1
CH = K * 2 + 1


def load_runtime():
    import diff_gaussian_rasterization_fastgs as fast

    assert fast._C.legs_roi_abi == 1
    mod = ct.CDLL(str(NATIVE / "v4_tiles.so"))
    fn = mod.trial
    i, p = ct.c_int, ct.c_void_p
    fn.argtypes = [i, p, p, p, i, i, i, i, p, p, p, p, i, p, p, p, p, p, p, p, p, p]
    fn.restype = i
    return fast._C, fn


def package(g):
    assert g.active_sh_degree == 3 and getattr(g, "delay_prune_mask", None) is None
    return (
        g.get_xyz,
        g.get_features_dc,
        g.get_features_rest,
        g.get_opacity,
        g.get_scaling,
        g.get_rotation,
    )


def project(native, cam, pc, colors=None, details=True):
    W, H = int(cam.image_width), int(cam.image_height)
    NT = ((W + 15) // 16) * ((H + 15) // 16)
    xyz, dc, sh, o, sz, r = pc
    e = torch.empty(0, device=xyz.device)
    black = torch.zeros(3, device=xyz.device)
    if colors is None:
        colors = e
    else:
        dc = sh = e
    out = native.rasterize_gaussians(
        black,
        xyz,
        colors,
        o,
        sz,
        r,
        1.0,
        e,
        e,
        cam.world_view_transform,
        cam.full_proj_transform,
        math.tan(cam.FoVx * 0.5),
        math.tan(cam.FoVy * 0.5),
        H,
        W,
        dc,
        sh,
        3,
        cam.camera_center,
        0.5,
        False,
        False,
        False,
        e,
    )
    if not details:
        return out[2]
    nkeys, _, col, rad, g, b, i, *_ = out
    assert nkeys >= 0 and g.data_ptr() % 128 == b.data_ptr() % 128 == i.data_ptr() % 128 == 0

    def field(buf, offset, count, dtype=torch.float32):
        offset = (offset + 127) // 128 * 128
        nb = count * torch.empty((), dtype=dtype).element_size()
        assert offset + nb <= buf.numel()
        return buf[offset : offset + nb].view(dtype), offset + nb

    n = len(xyz)
    z, a = field(g, 0, n)
    a = (a + 127) // 128 * 128 + 3 * n
    a = (a + 127) // 128 * 128 + 4 * n
    xy, a = field(g, a, n * 2)
    a = (a + 127) // 128 * 128 + 24 * n
    co, a = field(g, a, n * 4)
    rgb, a = field(g, a, n * 3)
    ids, a = field(b, 0, nkeys, torch.int32)
    a = (a + 127) // 128 * 128 + 4 * nkeys
    keys, a = field(b, a, nkeys, torch.int64)
    pos = (W * H * 4 + 127) // 128 * 128 + W * H * 4
    ranges, a = field(i, pos, NT * 2, torch.int32)
    assert col.shape == (3, H, W)
    return NS(
        img=col,
        depth=z,
        xy=xy.view(n, 2),
        co=co.view(n, 4),
        colors=rgb.view(n, 3),
        ids=ids,
        keys=keys,
        ranges=ranges.view(-1, 2),
        rad=rad,
        n=n,
    )


def tile_tasks(v, t, parent, inverse):
    nt = len(v.ranges)
    assert len(t.ranges) == nt
    # Each split removes an old point on all its tiles, plus two possible new points.
    # A clone adds a single point without removing any. A single GPU sort unions the tiles.
    dev = parent.device
    iold = inverse[v.ids]
    mask = iold >= 0
    base = iold[mask].to(torch.int64)
    oldtile = v.keys[mask] >> 32
    split_ids = (base[:, None] * A + torch.arange(K, device=dev)[None, :]) * nt + oldtile[:, None]
    new = t.ids.to(torch.int64)
    tag = (new // CH * A + new % CH // 2) * nt + (t.keys >> 32)
    # In a block of 17 new primitives, 0..15 are eight pairs and 16 is a clone.
    code = torch.cat((tag, split_ids.reshape(-1)))
    if code.numel() == 0:
        return None
    if code.numel() > 10000000:
        raise RuntimeError("Unexpected projected edit size")
    keys, pos = torch.unique(code, sorted=True, return_inverse=True)
    action = keys // nt
    tile = keys % nt
    row = action // A
    variant = action % A
    removed = torch.where(variant < K, parent[row], -1)
    # Bit 0/1 encode children on each tile. No child ever writes twice on one tile.
    bit = torch.zeros_like(keys, dtype=torch.int32)
    bit.index_add_(0, pos[: len(tag)], ((new % CH) % 2 + 1).to(torch.int32))
    left = row * CH + variant * 2
    right = (left + 1).clamp_max(t.n - 1)
    first = torch.where(bit == 0, -1, torch.where(bit == 2, right, left))
    both = bit == 3
    flip = both & (t.depth[right] < t.depth[left])
    a = torch.where(flip, right, first)
    b = torch.where(both, torch.where(flip, left, right), -1)
    return torch.stack((action, tile, removed, a, b), dim=1).to(torch.int32).contiguous()


def score(fn, v, t, parent, inverse, gt):
    _, H, W = v.img.shape
    tasks = tile_tasks(v, t, parent, inverse)
    dev = parent.device
    count = 0 if tasks is None else len(tasks)
    rc = torch.zeros(1, device=dev, dtype=torch.int32)
    result = torch.zeros((len(parent) * A, 3), device=dev)
    err = torch.zeros((), device=dev)
    if count:

        def ptr(x):
            assert x.is_cuda and x.is_contiguous()
            return x.data_ptr()

        assert gt.dtype == torch.uint8 and gt.shape == (H, W, 3)
        for start in range(0, count, 380000):
            qt = tasks[start : start + 380000]
            stats = torch.zeros((len(qt), 8), device=dev)
            code = fn(
                len(qt),
                ptr(qt),
                ptr(v.ranges),
                ptr(v.ids),
                len(v.ids),
                W,
                H,
                v.n,
                ptr(v.depth),
                ptr(v.xy),
                ptr(v.co),
                ptr(v.colors),
                t.n,
                ptr(t.depth),
                ptr(t.xy),
                ptr(t.co),
                ptr(t.colors),
                ptr(v.img),
                ptr(gt),
                ptr(stats),
                ptr(rc),
                torch.cuda.current_stream().cuda_stream,
            )
            if code != 0:
                raise RuntimeError("tile operator returned " + str(code))
            result.index_add_(0, qt[:, 0].long(), stats[:, :3])
            err = torch.maximum(err, stats[:, 7].amax())
            del stats
    return result.view(len(parent), A, 3), err, rc, count


def options(pc, parent, proposal, rotation, step):
    # Shape of proposal is [n, 2, 3]. Keep the exact first draw as option zero.
    device = parent.device
    n = len(parent)
    gen = torch.Generator(device=device)
    gen.manual_seed(2026122300 + step)
    xyz, dc, sh, op, scale, quat = [x[parent] for x in pc]
    shift = torch.randn(n, (K - 1) * 2, 3, device=device, generator=gen) * scale[:, None, :]
    sampled = xyz[:, None, :] + torch.bmm(shift, rotation.transpose(1, 2))
    xnew = torch.cat((proposal, sampled, xyz[:, None, :]), 1)
    repeat = lambda x: x.repeat_interleave(CH, dim=0).contiguous()
    sz = torch.exp(torch.log(scale / 1.6))[:, None, :].expand(n, 2 * K, 3)
    size = torch.cat((sz, scale[:, None, :]), 1)
    out = (
        xnew.reshape(-1, 3).contiguous(),
        repeat(dc),
        repeat(sh),
        repeat(op),
        size.reshape(-1, 3).contiguous(),
        repeat(quat),
    )
    return out, xnew[:, : 2 * K, :].reshape(n, K, 2, 3)


def proposed(pc, clone, split, deleted, layout):
    # Exact post-densification order: survivors, clones, then the first and second children.
    mask = torch.ones(len(pc[0]), device=split.device, dtype=torch.bool)
    mask[deleted] = False
    mask[split] = False
    idx = torch.cat([torch.where(mask)[0], clone, split, split])
    out = [v[idx].contiguous() for v in pc]
    if len(split):
        out[0][-2 * len(split) :] = layout.transpose(0, 1).reshape(-1, 3)
        out[4][-2 * len(split) :] = torch.exp(torch.log(out[4][-2 * len(split) :] / 1.6))
    return tuple(out)


def single_edit(pc, extra, parent, j, variant):
    start = j * CH + variant * 2
    n = 1 if variant == K else 2
    out = [torch.cat((x, y[start : start + n]), dim=0).contiguous() for x, y in zip(pc, extra)]
    if variant != K:
        out[3][parent[j]] = 0.0
    return tuple(out)


def diff(before, after, gt):
    old = (before.clamp(0, 1) - gt).abs()
    new = (after.clamp(0, 1) - gt).abs()
    return torch.stack(((old - new).sum() / 3, (old.square() - new.square()).sum() / 3))
