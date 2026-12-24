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

"""Train one frozen Stage2 variant. Official Inria is a separate unmodified entry."""
import math
import time
from pathlib import Path
from random import randint
from argparse import ArgumentParser, Namespace

import torch
from tqdm import tqdm
from runtime import activate
from freeze import METHODS, PROTOCOL, verify, write_json, separate, check
from arguments import ModelParams, PipelineParams, OptimizationParams

activate()

from utils.reduce import scatter_add
from utils.loss_utils import l1_loss
from fused_ssim import fused_ssim as fast_ssim
from gaussian_renderer import render_fastgs
from scene import Scene, GaussianModel
from utils.general_utils import safe_state, cosine_annealing
from utils.camera_utils import sampling_cameras
from utils.rl_utils import get_metric_score, get_gaussians_state_for_rl
from methods.dispatch import Method


def training(dataset, opt, pipe, version, plan):
    start = time.perf_counter()
    torch.cuda.reset_peak_memory_stats()
    output = Path(dataset.model_path)
    output.mkdir(parents=True, exist_ok=False)
    (output / "cfg_args").write_text(str(Namespace(**vars(dataset))), encoding="utf8")
    write_json(output / "optimizer.json", vars(opt))
    gaussians = GaussianModel(dataset.sh_degree, opt.optimizer_type, training_args=opt)
    scene = Scene(dataset, gaussians)
    gaussians.training_setup(opt)
    bg = torch.zeros(3, device="cuda")
    viewpoint_stack = scene.getTrainCameras().copy()
    my_viewpoint_stack = scene.getTrainCameras().copy()
    method = Method(version, plan, dataset, scene, gaussians)
    camlist = None
    ema = 0.0
    steps = tqdm(range(1, opt.iterations + 1), desc=version)
    for iteration in steps:
        gaussians.update_learning_rate(iteration)
        if iteration % 1000 == 0:
            gaussians.oneupSHdegree()
        if not viewpoint_stack:
            viewpoint_stack = scene.getTrainCameras().copy()
        regular = viewpoint_stack.pop(randint(0, len(viewpoint_stack) - 1))
        viewpoint_cam = method.next_view(iteration, regular)
        render_pkg = render_fastgs(viewpoint_cam, gaussians, pipe, bg, opt.mult)
        image = render_pkg["render"]
        viewspace_point_tensor = render_pkg["viewspace_points"]
        visibility_filter, radii = render_pkg["visibility_filter"], render_pkg["radii"]
        gt_image = viewpoint_cam.original_image.cuda()
        Ll1 = l1_loss(image, gt_image)
        ssim_value = fast_ssim(image.unsqueeze(0), gt_image.unsqueeze(0))
        loss = (1.0 - opt.lambda_dssim) * Ll1 + opt.lambda_dssim * (1.0 - ssim_value)
        loss.backward()
        with torch.no_grad():
            value = loss.item()
            if not math.isfinite(value):
                raise ValueError("Non-finite loss at %d" % iteration)
            ema = 0.4 * value + 0.6 * ema
            if iteration % 100 == 0:
                steps.set_postfix(loss=round(ema, 6), points=len(gaussians.get_xyz))
            if iteration == opt.iterations:
                scene.save(iteration)
                torch.save(
                    gaussians.rl_controller.capture(),
                    output / "point_cloud" / f"iteration_{iteration}" / "rl_controller.pth",
                )
            else:
                gaussians.optimizer_step(iteration)
        # Densification
        if iteration < opt.densify_until_iter:
            # Keep track of max radii in image-space for pruning
            gaussians.max_radii2D[visibility_filter] = torch.max(
                gaussians.max_radii2D[visibility_filter], radii[visibility_filter]
            )
            gaussians.add_densification_stats(viewspace_point_tensor, visibility_filter)

            if iteration > opt.densify_from_iter and iteration % opt.densification_interval == 0:
                camlist = sampling_cameras(my_viewpoint_stack)
                method.check_policy(iteration, camlist)

                gaussians.roi_reward.prepare(iteration, camlist, gaussians, pipe, bg, opt)
                gaussians_state_for_rl, metric_score, visible_mask, raw_pre = get_gaussians_state_for_rl(
                    camlist, gaussians, pipe, bg, opt
                )
                pre_metric_score = metric_score.clone()
                pre_visible_mask = visible_mask.clone()

                with torch.no_grad():
                    gaussians.densify_and_prune_rl(
                        0.005,
                        radii,
                        opt,
                        gaussians_state_for_rl,
                        iteration=iteration,
                        tb_writer=None,
                        visible_mask=visible_mask,
                    )

            if iteration % opt.opacity_reset_interval == 0 or (
                dataset.white_background and iteration == opt.densify_from_iter
            ):
                _min_opacity = 0.005
                if opt.use_prune_estimator and opt.dynamic_reset_opacity:
                    _min_opacity = cosine_annealing(
                        iteration - opt.densify_from_iter,
                        opt.densify_until_iter - opt.densify_from_iter,
                        opt.my_min_opacity_init,
                        opt.my_min_opacity_final,
                    )
                gaussians.reset_opacity(_min_opacity + 0.005)

            gaussians.orbit_roi.refresh(gaussians.get_xyz, iteration)

        if iteration % 3000 == 0 and iteration > opt.densify_until_iter and iteration < opt.iterations:
            gaussians.final_prune_rl(min_opacity=opt.my_min_opacity_final)

        delayed_iteration = iteration - opt.delay_iter_for_reward
        if (
            delayed_iteration > opt.densify_from_iter
            and delayed_iteration < opt.densify_until_iter
            and delayed_iteration % opt.densification_interval == 0
            and len(gaussians.rl_controller.transition["state_list"]) > 0
        ):
            torch.cuda.empty_cache()

            reward = gaussians.rl_controller.transition["reward_list"][-1].squeeze(-1).cuda()
            action = gaussians.rl_controller.transition["action_list"][-1].squeeze(-1).cuda()
            prune_mask = gaussians.rl_controller.transition["prune_mask_list"][-1].squeeze(-1).cuda()
            valid_mask = gaussians.rl_controller.transition["valid_mask_list"][-1].squeeze(-1).cuda()
            parent_mapping = gaussians.parent_mapping

            with torch.no_grad():
                new_metric_score, new_visible_mask, raw_post = get_metric_score(
                    camlist, gaussians, pipe, bg, opt
                )
                new_metric_score = scatter_add(
                    new_metric_score, parent_mapping, dim=0, dim_size=reward.shape[0]
                )
                new_visible_mask = scatter_add(
                    new_visible_mask.float(), parent_mapping, dim=0, dim_size=reward.shape[0]
                )
                final_visible_mask = torch.logical_and(pre_visible_mask, new_visible_mask.bool())
                valid_mask[(action != 3) & ~final_visible_mask] = False  # 忽略非删除点又没有同时在两次渲染中出现的点
                gaussians.rl_controller.transition["valid_mask_list"][-1] = valid_mask.cpu()

                if gaussians.roi_reward.active:
                    raw_post = scatter_add(raw_post, parent_mapping, dim=0, dim_size=reward.shape[0])
                lineage = (parent_mapping,) if version == "v3" else ()
                gaussians.roi_reward.finish(
                    iteration, valid_mask, raw_post, raw_pre, new_metric_score, pre_metric_score, *lineage
                )
                del raw_pre, raw_post
                points_improvement = new_metric_score[valid_mask] - pre_metric_score[valid_mask]
                reward[valid_mask] += points_improvement

                if getattr(opt, "rl_reward_norm", True) and pre_visible_mask.any():
                    reward_valid = reward[valid_mask]
                    if reward_valid.numel() > 0:
                        reward_mean = reward_valid.mean()
                        reward_std = reward_valid.std()
                        reward_valid = (reward_valid - reward_mean) / (reward_std + 1e-6)
                        reward[valid_mask] = reward_valid

                if opt.rl_use_my_value:
                    value = torch.zeros_like(reward)
                    prune_keep_mask = valid_mask & prune_mask & (action == 0)
                    non_prune_keep_mask = valid_mask & (~prune_mask) & (action == 0)
                    if prune_keep_mask.any():
                        value[valid_mask & prune_mask] = reward[prune_keep_mask].mean()
                    if non_prune_keep_mask.any():
                        value[valid_mask & (~prune_mask)] = reward[non_prune_keep_mask].mean()
                    gaussians.rl_controller.transition["value_list"].append(value.unsqueeze(-1).cpu())

                gaussians.rl_controller.transition["reward_list"][-1] = reward.unsqueeze(-1).cpu()

            if len(gaussians.rl_controller.transition["state_list"]) == opt.rl_rollout_batch_size:
                gaussians.rl_controller.update_learning_rate(delayed_iteration - opt.densify_from_iter)
                if not opt.rl_inference_only:
                    gaussians.rl_controller.learn(iteration=iteration, tb_writer=None)
                gaussians.parent_mapping = None
                gaussians.rl_controller.transition.clear()
                torch.cuda.empty_cache()

        torch.cuda.synchronize()
        method.after_step(iteration, gaussians, scene, viewpoint_stack, my_viewpoint_stack)
    torch.cuda.synchronize()
    stats = dict(
        method=version,
        iterations=opt.iterations,
        train_s=time.perf_counter() - start,
        gaussians=len(gaussians.get_xyz),
        peak_allocated_bytes=torch.cuda.max_memory_allocated(),
        peak_reserved_bytes=torch.cuda.max_memory_reserved(),
        loss_ema=ema,
    )
    write_json(output / "training_statistics.json", stats)
    return stats


def options(parser):
    lp = ModelParams(parser)
    op = OptimizationParams(parser)
    pp = PipelineParams(parser)
    parser.set_defaults(resolution=2, data_device="cpu")
    parser.add_argument("--method", required=True, choices=METHODS)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--seed", type=int, choices=PROTOCOL["seeds"], default=0)
    return lp, op, pp


def main():
    parser = ArgumentParser(description=__doc__, allow_abbrev=False)
    lp, op, pp = options(parser)
    args = parser.parse_args()
    defaults = vars(
        parser.parse_args(["--method", args.method, "--manifest", str(args.manifest), "--eval"])
    )
    mutable = {"model_path", "source_path", "seed"}
    bad = [k for k in defaults if k not in mutable and getattr(args, k) != defaults[k]]
    check(not bad, "Protocol override: " + str(bad))
    check(args.source_path and args.model_path, "Provide -s and a new -m")
    info, plan = verify(args.manifest, args.method, args.source_path)
    separate(args.model_path, args.source_path, info["photos"], args.manifest)
    safe_state(False, args.seed)
    training(lp.extract(args), op.extract(args), pp.extract(args), args.method, plan)


if __name__ == "__main__":
    main()
