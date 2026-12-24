"""One isolated job. This program never allocates GPUs or starts other scenes."""
import argparse
import ast
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import contextlib
from pathlib import Path

from PIL import Image
from freeze import METHODS, PROTOCOL, BINS, check, digest, read_json, write_json, verify, separate

ROOT = Path(__file__).resolve().parent
IT = str(PROTOCOL["iterations"])
COLUMNS = (
    "group,scenario,mode,method,stage1_src,stage1_md5,resolution,iters,seed,"
    "psnr,ssim,lpips,roi_psnr,roi_ssim,roi_lpips,mask_psnr,dilution,"
    "gaussians,train_min,peak_mem_gb,model_mb,render_s_per_frame,"
    "reg_rate,sparse_points,reproj_px,sfm_min,gps_residual_m,status,notes"
).split(",")


def identity(src):
    """Support a cloned repository or an unpacked source archive."""
    try:
        head = subprocess.check_output(
            ["git", "-C", str(src), "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        head = None
    import hashlib

    h = hashlib.sha256()
    suffixes = {".py", ".cu", ".cpp", ".h", ".hpp", ".inl", ".cuh", ".sh"}
    for p in sorted(src.rglob("*")):
        if p.suffix not in suffixes or not p.is_file():
            continue
        if any(
            part.startswith(".") or part in ("build", "dist", "output", "__pycache__")
            for part in p.relative_to(src).parts
        ):
            continue
        h.update(p.relative_to(src).as_posix().encode() + b"\0" + bytes.fromhex(digest(p)))
    return dict(commit=head, source_sha256=h.hexdigest())


def baseline_view(source, dest):
    """Shield the immutable sparse tree from the official loader's PLY creation."""
    separate(dest, source)
    dest.mkdir(parents=True, exist_ok=False)
    sparse = dest / "sparse" / "0"
    sparse.mkdir(parents=True)
    for k in BINS:
        shutil.copyfile(source / "sparse" / "0" / k, sparse / k)
    # The shared photos are read-only. Only sparse files in this private view can acquire a PLY.
    try:
        (dest / "images").symlink_to((source / "images").resolve(), target_is_directory=True)
    except OSError as exc:
        if getattr(exc, "winerror", None) != 1314:
            raise
        # Unprivileged Windows checkouts cannot always create symlinks.
        shutil.copytree(source / "images", dest / "images", copy_function=shutil.copyfile)
    return dest


def config_fields(output):
    tree = ast.parse((output / "cfg_args").read_text(encoding="utf8").strip(), mode="eval").body
    check(
        isinstance(tree, ast.Call)
        and isinstance(tree.func, ast.Name)
        and tree.func.id == "Namespace"
        and not tree.args,
        "Unexpected cfg_args",
    )
    return {
        kw.arg: ast.literal_eval(kw.value)
        for kw in tree.keywords
        if kw.arg
        in (
            "resolution",
            "eval",
            "llffhold",
            "source_path",
            "iterations",
            "seed",
            "densify_grad_threshold",
            "model_path",
            "images",
        )
    }


def check_artifacts(output, source, split):
    """Check dimensions, held-out filenames AND decoded GT pixels, including their order."""
    cfg = config_fields(output)
    check(
        cfg.get("resolution") == 2
        and cfg.get("eval") is True
        and cfg.get("llffhold", 8) == 8
        and cfg.get("iterations", 30000) == 30000,
        "Wrong cfg_args or iterations",
    )
    cloud = output / "point_cloud" / ("iteration_" + IT) / "point_cloud.ply"
    with cloud.open("rb") as f:
        header = f.read(16384).split(b"end_header", 1)[0]
    count = re.search(rb"(?m)^element vertex (\d+)", header)
    check(count and int(count[1]) > 0, "No valid final point cloud")
    held = output / "test" / ("ours_" + IT)
    names = [f"{i:05d}.png" for i in range(len(split["test"]))]
    for d in ("gt", "renders"):
        check(sorted(p.name for p in (held / d).glob("*.png")) == names, "Unexpected frames in " + d)
    for key, n in zip(names, split["test"]):
        shape = tuple(split["size_at_res2"][n])
        with Image.open(held / "renders" / key) as rgb, Image.open(held / "gt" / key) as gt:
            check(gt.size == shape == rgb.size, "Resolution drift for " + n)
            rgb.verify()
            with Image.open(source / "images" / n) as original:
                check(
                    original.resize(shape).tobytes() == gt.convert("RGB").tobytes(),
                    "Ground truth split, order or resize mismatch: " + n,
                )
    return dict(
        gaussians=int(count[1]),
        model_mb=cloud.stat().st_size / 1e6,
        frames=len(names),
        cfg=cfg,
        point_cloud=str(cloud),
        cloud_sha256=digest(cloud),
    )


def driver_info():
    selected = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    check(re.fullmatch(r"\d+|GPU-[0-9a-fA-F-]+", selected), "Set one assigned CUDA_VISIBLE_DEVICES")

    def query(args):
        return subprocess.check_output(
            ["nvidia-smi", "-i", selected, *args, "--format=csv,noheader"], text=True, timeout=20
        ).strip()

    info = query(["--query-gpu=index,uuid,name,memory.total,memory.free,driver_version"])
    active = query(["--query-compute-apps=pid"])
    check(not active, "GPU already in use; select a different assigned device")
    return dict(visible=selected, description=info)


@contextlib.contextmanager
def monitor(card, path, label):
    """CUDA process memory sampled the same way for Inria and all variants."""
    if label != "train":
        yield None
        return
    path = path / "vram_samples.csv"
    with path.open("xb") as f:
        sampler = subprocess.Popen(
            [
                "nvidia-smi",
                "-i",
                card["gpu"]["visible"],
                "--query-compute-apps=pid,used_gpu_memory",
                "--format=csv,noheader,nounits",
                "--loop-ms=250",
            ],
            stdout=f,
            stderr=subprocess.STDOUT,
        )
        result = {}
        try:
            yield result
        finally:
            # This handle belongs solely to this job's telemetry process.
            if sampler.poll() is None:
                sampler.terminate()
            sampler.wait(timeout=15)
    rows = [
        re.fullmatch(r"\s*(\d+),\s*(\d+)\s*", line)
        for line in path.read_text(errors="replace").splitlines()
    ]
    data = [int(r[2]) for r in rows if r and int(r[1]) == result["pid"]]
    card["memory_samples"] = len(data)
    if data:
        card["peak_mem_gb"] = max(data) * 2**20 / 1e9
    others = {int(r[1]) for r in rows if r and int(r[1]) != result["pid"]}
    check(not others, "GPU was shared during the run. Exclude from timing comparisons.")


def execute(card, path, label, cmd, cwd, env):
    cmd = [str(a) for a in cmd]
    path = Path(path)
    meta = dict(name=label, argv=cmd, cwd=str(cwd), log=str(path / (label + ".log")))
    card["commands"].append(meta)
    write_json(path / "run_card.json", card)
    start = time.perf_counter()
    print(label, flush=True)
    with (path / (label + ".log")).open("xb") as f, monitor(card, path, label) as telemetry:
        process = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT)
        if telemetry is not None:
            telemetry["pid"] = process.pid
        code = process.wait()
    meta["seconds"] = time.perf_counter() - start
    meta["exit"] = code
    check(code == 0, label + " failed. See " + meta["log"])
    return meta["seconds"]


def official_flags(official, py, seed, env):
    """Detect supported flags. An unsupported nonzero seed must never be relabeled."""
    help_text = subprocess.check_output(
        [py, "-B", "train.py", "--help"],
        cwd=official,
        env=env,
        text=True,
        stderr=subprocess.STDOUT,
        timeout=120,
    )
    flags = ["--densify_grad_threshold", "0.0002"]
    if re.search(r"--llffhold\b", help_text):
        flags += ["--llffhold", "8"]
    if re.search(r"--seed\b", help_text):
        flags += ["--seed", str(seed)]
    elif seed != 0:
        raise ValueError(
            "Frozen Inria has no --seed switch. Agree on a common multi-seed launcher first."
        )
    else:
        utils = official / "utils/general_utils.py"
        text = utils.read_text(encoding="utf8") if utils.is_file() else ""
        check(
            re.search(r"torch\.manual_seed\(\s*0\s*\)", text),
            "Cannot prove seed=0 from the frozen baseline. Inspect its entry point.",
        )
    return flags


def match_baseline(baseline, card):
    a = read_json(baseline / "run_card.json")
    check(a["method"] == "official" and a["status"] == "ok", "Complete baseline metrics before Mode A")
    for k in (
        "scenario",
        "group",
        "seed",
        "resolution",
        "iters",
        "stage1_md5",
        "manifest_sha256",
        "evaluator",
        "official",
        "roi_photos",
    ):
        check(a[k] == card[k], "Baseline mismatch: " + k)
    return digest(baseline / "run_card.json")


def run(args):
    folder = args.manifest.resolve()
    info = read_json(folder / "manifest.json")
    source = Path(info["source"])
    out = args.out.resolve()
    official = args.official.resolve()
    roi = args.roi_project.resolve()
    photos = args.roi_photos.resolve()
    base = args.method == "official"
    check(base == (args.baseline is None), "Pass --baseline for each Stage2 method only")
    check(not out.is_symlink() and args.min_free_gb >= 0, "Invalid output or disk reserve")
    separate(
        out,
        folder,
        source,
        info["photos"],
        official,
        photos,
        roi,
        ROOT,
        *([args.baseline] if not base else []),
    )
    check(not out.exists(), "Refusing to overwrite a run")
    out.mkdir(parents=True)
    model = out / "model"
    card = dict(
        scenario=info["scenario"],
        group=info["group"],
        method=args.method,
        mode="baseline" if base else "A",
        seed=args.seed,
        resolution=2,
        iters=30000,
        stage1_src=str(source),
        stage1_md5=info["stage1_md5"],
        manifest=str(folder),
        manifest_sha256=digest(folder / "manifest.json"),
        protocol=PROTOCOL,
        roi_photos=str(photos),
        model=str(model),
        commands=[],
        status="running",
        notes="",
        python=sys.executable,
        machine=platform.machine(),
        created_utc=time.strftime("%FT%TZ", time.gmtime()),
    )
    try:
        write_json(out / "run_card.json", card)
        verify(folder, args.method, source)
        split = read_json(folder / "test_index.json")
        check(photos.is_dir() and roi.is_dir(), "Missing frozen ROI evaluator or photo source")
        check(
            all((official / k).is_file() for k in ("train.py", "render.py", "metrics.py")),
            "Missing official Inria entry points",
        )
        card.update(
            code=identity(official if base else ROOT),
            official=identity(official),
            evaluator=identity(roi / "roi_metrics" if (roi / "roi_metrics").is_dir() else roi),
            gpu=driver_info(),
            disk_free_bytes=shutil.disk_usage(out).free,
        )
        check(card["disk_free_bytes"] >= args.min_free_gb * 1e9, "Disk reserve too low")
        if not base:
            card["baseline"] = str(args.baseline.resolve())
            card["baseline_card_sha256"] = match_baseline(args.baseline, card)
            card["extensions"] = read_json(ROOT / ".native" / "build.json")
        py = sys.executable
        env = os.environ.copy()
        env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED=str(args.seed))
        env.pop("PYTHONPATH", None)
        if base:
            flags = official_flags(official, py, args.seed, env)
            stage = baseline_view(source, out / "stage1_view")
            trainer = official
            render_flags = []
        else:
            stage = source
            trainer = ROOT
            flags = [
                "--method",
                args.method,
                "--manifest",
                folder,
                "--seed",
                args.seed,
                "--llffhold",
                8,
                "--grad_thresh",
                "0.0001",
                "--grad_abs_thresh",
                "0.0004",
                "--mult",
                "0.5",
                "--data_device",
                "cpu",
                "--densification_interval",
                100,
                "--optimizer_type",
                "default",
            ]
            render_flags = ["--manifest", folder]
        train = [
            py,
            "-B",
            "train.py",
            "-s",
            stage,
            "-m",
            model,
            "--eval",
            "--resolution",
            "2",
            "--iterations",
            IT,
            *flags,
        ]
        render = [py, "-B", "render.py", "-m", model, "--iteration", IT, "--skip_train", *render_flags]
        metrics = [py, "-B", "metrics.py", "-m", model]
        score = [
            py,
            "-B",
            "-m",
            "roi_metrics",
            "--model-dir",
            model,
            "--photo-dir",
            photos,
            "--half-xy",
            "2.0",
            "--gpu",
            "0",
            "--quiet",
        ]
        card["environment"] = {
            k: env.get(k)
            for k in (
                "CUDA_VISIBLE_DEVICES",
                "CUDA_DEVICE_ORDER",
                "PYTHONHASHSEED",
                "PYTHONDONTWRITEBYTECODE",
            )
        }
        card["train_min"] = execute(card, out, "train", train, trainer, env) / 60
        card["train_it_s"] = 30000 / (60 * card["train_min"])
        card["render_wall_s"] = execute(card, out, "render", render, trainer, env)
        card.update(check_artifacts(model, source, split))
        config = card["cfg"]
        if "source_path" in config:
            check(
                Path(config["source_path"]).resolve() == stage.resolve(), "Unexpected input in cfg_args"
            )
        if "seed" in config:
            check(config["seed"] == args.seed, "Wrong seed in cfg_args")
        if base and "densify_grad_threshold" in config:
            check(config["densify_grad_threshold"] == 0.0002, "Wrong baseline densification threshold")
        card["render_wall_s_per_frame"] = card["render_wall_s"] / card["frames"]
        card["render_s_per_frame"] = card["render_wall_s_per_frame"]
        card["render_time_scope"] = "render.py wall time / test frames, including loading and PNG writes"
        if not base:
            train_stats = read_json(model / "training_statistics.json")
            check(
                train_stats["iterations"] == 30000 and train_stats["gaussians"] == card["gaussians"],
                "Final training statistics do not match the model",
            )
            card["optimizer"] = read_json(model / "optimizer.json")
            card["native_peak_allocated_gb"] = train_stats["peak_allocated_bytes"] / 1e9
            card["native_render_s_per_frame"] = read_json(model / "render_statistics.json")[
                "render_s_per_frame"
            ]
        execute(card, out, "global", metrics, official, env)
        execute(card, out, "roi", score, roi, env)
        verify(folder, args.method, source)
        card.update(status="await_metrics", notes="Check ROI, MASK and runtime fields with collect.py")
    except BaseException as e:
        card.update(status="failed", notes=str(e) or type(e).__name__)
        raise
    finally:
        write_json(out / "run_card.json", card)
    print(out / "run_card.json")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--method", choices=("official", *METHODS), required=True)
    p.add_argument("--seed", type=int, choices=PROTOCOL["seeds"], default=0)
    for k in ("manifest", "out", "official", "roi-project", "roi-photos", "baseline"):
        p.add_argument("--" + k, type=Path, required=k != "baseline")
    p.add_argument(
        "--min-free-gb",
        type=float,
        default=10,
        help="Free disk floor before starting. Set based on local storage.",
    )
    run(p.parse_args())
