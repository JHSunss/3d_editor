"""Exercise every method through the first delayed reward on synthetic data only."""
import argparse
import gc
import json
import tempfile
from pathlib import Path

from tests.fixture import fixture
from freeze import freeze, verify, stage_manifest, METHODS
from train import training, options
from render import render
import torch


def run(methods):
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        stage, photos, names = fixture(base)
        original = stage_manifest(stage)
        folder = base / "manifest"
        info = freeze(stage, photos, folder, "toy", "toy")
        assert info["status"] == "ok", info
        for method in methods:
            path = base / method
            parser = argparse.ArgumentParser()
            lp, op, pp = options(parser)
            a = parser.parse_args(
                [
                    "-s",
                    str(stage),
                    "-m",
                    str(path),
                    "--method",
                    method,
                    "--manifest",
                    str(folder),
                    "--eval",
                ]
            )
            _, plan = verify(folder, method, stage)
            import random, numpy as np

            random.seed(0)
            np.random.seed(0)
            torch.manual_seed(0)
            cfg = op.extract(a)
            # Keep the normal 30k LR schedule and normal ROI start; no benchmark result.
            cfg.iterations = 3150
            stats = training(lp.extract(a), cfg, pp.extract(a), method, plan)
            assert stats["gaussians"] > 0 and (path / "roi_box_3000.json").exists()
            assert len((path / "roi_events.jsonl").read_text().splitlines()) == 1
            if method in ("v2", "v3"):
                assert json.loads((path / "roi_rewards.jsonl").read_text())["reused"] == 10
            if method == "v4":
                log = json.loads((path / "v4_proposals.jsonl").read_text())
                assert len(log["panel"]) == 24 and len(log["guards"]) == 8
                assert log["n_scored"] > 0, log
            if method == "v5":
                assert len((path / "v5_focus.jsonl").read_text().splitlines()) == 25
                assert len(json.loads((path / "schedule_3050.json").read_text())["arms"]["D"]) == 25
            gc.collect()
            torch.cuda.empty_cache()
            result = render(lp.extract(a), pp.extract(a), plan, cfg.iterations)
            assert list(result["image_names"].values()) == names[::8]
            assert original == stage_manifest(stage)
            print("PASS", method, stats["gaussians"], "points", result["frames"], "frames", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--methods", nargs="+", choices=METHODS, default=METHODS)
    run(parser.parse_args().methods)
