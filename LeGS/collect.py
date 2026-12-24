"""Ingest verified field paths from the target evaluator. Never infer a missing metric."""
import argparse
import math
from pathlib import Path

from freeze import check, read_json, write_json, digest

METRICS = ("psnr", "ssim", "lpips", "roi_psnr", "roi_ssim", "roi_lpips", "mask_psnr")
EFFICIENCY = ("gaussians", "train_min", "peak_mem_gb", "model_mb", "render_s_per_frame")


def lookup(model, ref):
    filename, sep, selector = ref.partition("#/")
    p = (model / filename).resolve()
    check(
        sep and not Path(filename).is_absolute() and p.is_relative_to(model.resolve()),
        "Expected a local relative results file and JSON pointer",
    )
    value = read_json(p)
    for part in selector.split("/"):
        key = part.replace("~1", "/").replace("~0", "~")
        value = value[int(key)] if isinstance(value, list) else value[key]
    check(type(value) in (int, float) and math.isfinite(value), "Missing or non-finite value for " + ref)
    return value, digest(p)


def collect(folder, fields):
    file = folder / "run_card.json"
    record = read_json(file)
    mapping = read_json(fields)
    if record["status"] == "ok":
        check(record["fields_sha256"] == digest(fields), "Cannot remap a completed run")
        return record
    check(record["status"] == "await_metrics", "Training or rendering incomplete")
    model = Path(record["model"])
    check(model.resolve() == (folder / "model").resolve(), "Unexpected model path")
    check(set(mapping) == set(METRICS), "Require seven explicit field paths, including mask_psnr")
    check(len(set(mapping.values())) == len(METRICS), "Do not reuse a metric in another field")
    scores = {}
    evidence = {}
    for k in METRICS:
        scores[k], evidence[k] = lookup(model, mapping[k])
    for k in EFFICIENCY:
        x = record.get(k)
        check(type(x) in (float, int) and math.isfinite(x) and x > 0, "Missing efficiency metric: " + k)
    check(scores["lpips"] >= 0 and scores["roi_lpips"] >= 0, "Invalid LPIPS")
    check(all(-1 <= scores[k] <= 1 for k in ("ssim", "roi_ssim")), "Invalid SSIM")
    scores["dilution"] = scores["roi_psnr"] - scores["psnr"]
    if record["mode"] == "A":
        base = Path(record["baseline"]) / "run_card.json"
        check(
            digest(base) == record["baseline_card_sha256"]
            and read_json(base)["fields_sha256"] == digest(fields),
            "Baseline or field mapping changed",
        )
    record.update(
        **scores,
        field_sources=mapping,
        fields_sha256=digest(fields),
        evidence=evidence,
        status="ok",
        notes="",
    )
    write_json(folder / "validated_metrics.json", dict(values=scores, sources=mapping, sha256=evidence))
    write_json(file, record)
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--fields", type=Path, required=True)
    a = parser.parse_args()
    card = collect(a.run, a.fields)
    print(card["method"], card["scenario"], card["status"], card["roi_psnr"])
