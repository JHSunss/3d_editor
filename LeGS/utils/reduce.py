"""The two dim-0 torch_scatter operations used by the original PPO code.

For this input shape a dense scatter_add_ is sufficient. No separate wheel is needed.
"""
import torch


def scatter_add(src, index, dim, dim_size):
    if dim != 0 or src.shape[0] != index.numel():
        raise ValueError("Expected a single parent for each child")
    ids = index.reshape((-1,) + (1,) * (src.ndim - 1)).expand_as(src)
    return src.new_zeros((dim_size, *src.shape[1:])).scatter_add_(0, ids, src)


def scatter_mean(src, index, dim, dim_size):
    total = scatter_add(src, index, dim, dim_size)
    counts = scatter_add(torch.ones_like(src), index, dim, dim_size)
    return total / counts.clamp_min_(1)
