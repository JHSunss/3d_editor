"""Command line for repeatable evidence checks and building one reviewed scene."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from .common import read_document, write_document
from .demo import sample_plan
from .mesh import read_mesh
from .registration import angle_windows, solve_pose
from .scene import analyze, prepare, write_ledger
from .survey import align, survey
from .viewer import generate_viewer


def new_output(path):
    path = path.resolve()
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise ValueError(f"Choose an empty output directory to preserve previous runs: {path}")
    path.mkdir(parents=True, exist_ok=True)
    return path


def build(plan, options):
    plan = prepare(plan)
    audit = analyze(plan)
    out = new_output(options.out)
    write_document(out / "scene.json", plan)
    write_ledger(out, plan, audit)
    if not options.no_viewer:
        generate_viewer(out / "index.html", plan, audit)
    if options.mesh_check:
        raw, _ = read_mesh(options.mesh_check)
        points = (raw - np.array(plan["origin"])) * plan["metres_per_unit"]
        checks = {
            r["id"]: angle_windows(points, r, plan["rotation"])
            for r in plan["objects"]
            if r.get("role") == "antenna"
        }
        write_document(out / "angle_checks.json", checks)
    if options.blender or options.render or options.ifc:
        command = [sys.executable, "-m", "agentic3d.blender", str(out / "scene.json"), str(out)]
        if options.render:
            command.append("--render")
        if options.ifc:
            command.append("--ifc")
        subprocess.run(command, check=True)
    print(f"Built {audit['objects']} instances and {audit['solids']} solids in {out}")


def parser():
    p = argparse.ArgumentParser(
        prog="agentic3d",
        description="Inspect evidence, build one reviewed tower, verify the artifacts.",
    )
    cmds = p.add_subparsers(required=True, dest="command")
    for name, description in [
        ("demo", "Generate a synthetic tower"),
        ("build", "Compile a reviewed metric scene"),
    ]:
        sub = cmds.add_parser(name, help=description)
        if name == "build":
            sub.add_argument("plan", type=Path, help="Reviewed scene.json or resolved.json.gz")
        sub.add_argument("--out", required=True, type=Path, help="New or empty output directory")
        sub.add_argument(
            "--blender", action="store_true", help="Save and reopen a metric .blend file"
        )
        sub.add_argument(
            "--ifc", action="store_true", help="Build Blender and export, re-open and validate IFC4"
        )
        sub.add_argument(
            "--render", action="store_true", help="Also render the Blender scene to PNG"
        )
        sub.add_argument("--no-viewer", action="store_true", help="Skip standalone 3D preview")
        sub.add_argument(
            "--mesh-check", type=Path, help="Re-fit normal angles in the original mesh frame"
        )
    survey_parser = cmds.add_parser(
        "survey", help="Read photo metadata and/or inspect connected mesh patches"
    )
    survey_parser.add_argument("--mesh", type=Path)
    survey_parser.add_argument("--photos", type=Path)
    survey_parser.add_argument(
        "--limit", type=int, default=20, help="Maximum number of ranked patches for plane fitting"
    )
    survey_parser.add_argument("--min-faces", type=int, default=5)
    survey_parser.add_argument("--out", required=True, type=Path)
    for name, help_msg in [
        ("align", "Estimate metric scale and north from local-to-ENU pairs"),
        ("pose", "Fit a camera to 3D-2D correspondences"),
        ("audit", "Validate a reviewed scene without exporting it"),
    ]:
        cmd = cmds.add_parser(name, help=help_msg)
        cmd.add_argument("data", type=Path)
    return p


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    try:
        if args.command in ("build", "demo"):
            build(sample_plan() if args.command == "demo" else read_document(args.plan), args)
            return 0
        if args.command == "survey":
            result = survey(
                new_output(args.out), args.mesh, args.photos, args.limit, args.min_faces
            )
        else:
            data = read_document(args.data)
            if args.command == "align":
                result = align(data)
            elif args.command == "pose":
                result = solve_pose(**data)
            else:
                result = analyze(prepare(data))
                result.pop("measurements")
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        ImportError,
        subprocess.CalledProcessError,
    ) as exc:
        p.error(str(exc))
