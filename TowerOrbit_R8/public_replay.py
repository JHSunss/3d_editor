"""Recreate the R8 synthetic test from procedural inputs only. Never open field data."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def outcome_digest(rows):
    fields = ("case", "plan", "turns", "stops", "photos", "primary", "base", "primary_reason")
    text = "".join("|".join(r[k] for k in fields) + "\n"
                   for r in sorted(rows, key=lambda u: (u["case"], u["plan"])))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def prepare(work):
    # Run the published, unmodified generators in isolation. They write cohort logs.
    for folder in ["rules", "src", "tools", "tests"]:
        shutil.copytree(ROOT / folder, work / folder, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for folder in ["data", "results", "reports", "cache"]:
        (work / folder).mkdir()
    seeds = read(work / "tests/previous_seeds.json")
    for group in ("learn7", "tune7", "check7", "tall7", "blind7"):
        # The old cohorts are consulted solely to disallow reuse of their random seeds.
        registry = [{"config": {"seed": n}} for n in seeds[group]]
        (work / "data" / (group + ".json")).write_text(json.dumps(registry), encoding="utf-8")
    for generator in ("cohort8", "confirm8"):
        subprocess.run(["node", "tools/" + generator + ".js"], cwd=work, check=True)
    for lock in ("cohorts8", "confirm_cohort8"):
        info = read(ROOT / "rules" / (lock + ".json"))
        for item in info["groups"]:
            f = work / "data" / (item["key"] + ".json")
            if sha(f) != item["hash"] or len(read(f)) != item["layouts"]:
                raise ValueError("Synthetic input differs from the frozen version: " + item["key"])
    if sha(work / "data/twin8.json") != read(ROOT / "rules/cohorts8.json")["twin"]:
        raise ValueError("Wrong control geometry")
    subprocess.run(["node", "tests/structure8.js"], cwd=work, check=True)


def score(work, full, bridge):
    if bridge:
        subprocess.run([sys.executable, "-B", "tests/routebridge.py", "confirm8", "follow8"],
                       cwd=work, check=True)
    config = read(ROOT / "rules/follow8.json")
    plans = config["menu"]
    expected = read(ROOT / "tests/synthetic_checks.json")
    target = expected["example"]
    if full:
        subprocess.run(["node", "tools/mesh.js", "confirm8"], cwd=work, check=True)
    else:
        script = """
const fs = require("node:fs");
const {writeScene} = require("./tools/mesh");
const c = require("./data/confirm8.json").find(x => x.config.id === process.argv[1]);
fs.mkdirSync("cache/mesh/confirm8", {recursive: true});
writeScene(c.config, "cache/mesh/confirm8");
"""
        subprocess.run(["node", "-e", script, target], cwd=work, check=True)
    sys.path.insert(0, str(work / "src"))
    from study7 import runtable
    runtable("confirm8", plans, "public", units=False, bands=False,
             subset_names=None if full else [target])
    with (work / "results/public_cases.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    wanted = expected["all" if full else "single"]
    if len(rows) != wanted["rows"] or outcome_digest(rows) != wanted["sha256"]:
        raise ValueError("Different test outcomes. Check Node, Python and numerical versions.")
    for key in ["A", "MixU", "R7U", "B8U", "C8U", "C8K", "F8U", "F8K"]:
        g = [q for q in rows if q["plan"] == key]
        passed = sum(q["primary"] == "True" for q in g)
        mean = [sum(float(q[k]) for q in g) / len(g) for k in ("sqrt", "linear")]
        if full and key == "C8U":
            if passed != 215 or [round(t, 2) for t in mean] != [79.45, 84.66]:
                raise ValueError("Unexpected C8U summary")
        print(f"{key:5} {passed:3}/{len(g)}  nominal energy {mean[0]:.2f}% / {mean[1]:.2f}%")
    print(f"Verified {len(rows)} plan-condition pairs from regenerated synthetic inputs.")


def main():
    if not __debug__:
        raise SystemExit("Run without Python -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="All 80 layouts instead of one")
    parser.add_argument("--bridge", action="store_true", help="Also compare Node and Python camera arrays")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.workers <= 32:
        parser.error("--workers must be in [1,32]")
    os.environ["ORBIT_WORKERS"] = str(args.workers)
    with tempfile.TemporaryDirectory(prefix="TowerOrbit-public-") as folder:
        prepare(Path(folder))
        score(Path(folder), args.full, args.bridge)


if __name__ == "__main__":
    main()
