#
# Copyright (C) 2023, Inria
# GRAPHDECO research group, https://team.inria.fr/graphdeco
# All rights reserved.
#
# This software is free for non-commercial, research and evaluation use
# under the terms of the LICENSE.md file.
#
# For inquiries contact  george.drettakis@inria.fr
#

"""Render the frozen holdout once, using the same native renderer for v1–v5."""
from pathlib import Path
from argparse import ArgumentParser
import time
import torch
import torchvision
from runtime import activate
from freeze import write_json, read_json, check, verify, separate
from arguments import ModelParams, PipelineParams, get_combined_args

activate()
from scene import Scene, GaussianModel
from utils.general_utils import safe_state
from gaussian_renderer import render_fastgs


@torch.no_grad()
def render(dataset, pipe, plan, iteration):
    output = Path(dataset.model_path)
    gaussians = GaussianModel(dataset.sh_degree, optimizer_type="default")
    scene = Scene(dataset, gaussians, load_iteration=iteration, shuffle=False)
    plan.check_split(scene.getTrainCameras(), scene.getTestCameras())
    dest = output / "test" / f"ours_{iteration}"
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "renders").mkdir()
    (dest / "gt").mkdir()
    bg = torch.zeros(3, device="cuda")
    times = []
    mapping = {}
    for i, view in enumerate(scene.getTestCameras()):
        key = f"{i:05d}.png"
        assert view.image_name == Path(plan.split["test"][i]).stem
        mapping[key] = plan.split["test"][i]
        torch.cuda.synchronize()
        t = time.perf_counter()
        result = render_fastgs(view, gaussians, pipe, bg, 0.5)["render"]
        torch.cuda.synchronize()
        times.append(time.perf_counter() - t)
        check(torch.isfinite(result).all().item(), "Non-finite pixels")
        torchvision.utils.save_image(result, dest / "renders" / key)
        torchvision.utils.save_image(view.original_image, dest / "gt" / key)
    stats = dict(
        iteration=iteration,
        frames=len(times),
        render_s_per_frame=sum(times) / len(times),
        frames_per_s=len(times) / sum(times),
        per_frame_s=times,
        image_names=mapping,
    )
    write_json(output / "render_statistics.json", stats)
    return stats


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__, allow_abbrev=False)
    model = ModelParams(parser, sentinel=True)
    pipe = PipelineParams(parser)
    parser.add_argument("--iteration", type=int, choices=[30000], default=30000)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--skip_train", action="store_true", required=True)
    args = get_combined_args(parser)
    dataset = model.extract(args)
    check(dataset.eval and dataset.resolution == 2 and dataset.llffhold == 8, "Invalid render settings")
    stats = read_json(Path(dataset.model_path) / "training_statistics.json")
    check(stats["iterations"] == 30000, "Incomplete training")
    info, plan = verify(args.manifest, stats["method"], dataset.source_path)
    separate(dataset.model_path, dataset.source_path, info["photos"], args.manifest)
    safe_state(False)
    render(dataset, pipe.extract(args), plan, 30000)
