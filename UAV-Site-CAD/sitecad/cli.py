"""Public commands for photo survey, review, and CAD issuance."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .photos import SurveyError, inventory, prepare_images
from .scene import dump_json, load_json


def folder(value):
    return Path(value).expanduser().resolve()


def bounded(minimum, maximum):
    def convert(s):
        n = int(s)
        if not minimum <= n <= maximum:
            raise argparse.ArgumentTypeError(f"expected {minimum}–{maximum}")
        return n

    return convert


def setup():
    p = argparse.ArgumentParser(
        prog="sitecad", description="Offline UAV photographs → three editable site drawings"
    )
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)
    for name, desc in [
        ("run", "Survey photos and deliver three drawings"),
        ("survey", "Reconstruct photos once and prepare offline review"),
        ("build", "Draw from a local survey cache, optionally using marks"),
        ("draw", "Redraw an edited site.json file"),
        ("demo", "Generate a synthetic four-leg site"),
        ("gui", "Open the desktop launcher"),
    ]:
        q = sub.add_parser(name, help=desc)
        if name == "gui":
            continue
        if name in ("run", "survey"):
            q.add_argument("photos", type=folder)
            q.add_argument(
                "--max-side",
                type=bounded(640, 5000),
                default=2100,
                help="Longest prepared image edge in pixels",
            )
            q.add_argument("--features", type=bounded(512, 32768), default=7200)
            q.add_argument("--threads", type=bounded(1, 32), default=3)
            q.add_argument("--exhaustive", action="store_true", help="Match every image pair (expensive)")
            q.add_argument(
                "--work",
                type=folder,
                required=name == "survey",
                help="New private cache, outside photo folder",
            )
        if name == "run":
            q.add_argument("--reviewed", type=folder, help="Existing survey with Rebuild/Config and Data/")
        if name == "build":
            q.add_argument("work", type=folder)
            q.add_argument("--marks", type=folder, help="JSON exported by work/review.html")
        if name == "draw":
            q.add_argument("site", type=folder)
        if name in ("run", "build"):
            q.add_argument(
                "--pairs",
                type=bounded(0, 500),
                default=80,
                help="Upper limit for local stereo pairs (0 for sparse only)",
            )
            q.add_argument("--no-panels", action="store_true", help="Disable visual panel proposals")
            q.add_argument(
                "--gnss-tolerance",
                type=float,
                default=1.5,
                help="RANSAC threshold for camera centres, metres",
            )
        if name != "survey":
            q.add_argument("--out", type=folder, required=True, help="New destination, never overwritten")
            q.add_argument("--dwg", choices=["auto", "required", "off"], default="auto")
            q.add_argument("--oda", type=folder, help="Local ODA File Converter executable")
        if name != "draw":
            q.add_argument("--station", help="Drawing title / station ID")
    return p


def run_command(a):
    if a.command == "gui":
        from .gui import main

        return main()
    from .delivery import deliver, oda_path

    if a.command != "survey":
        if a.out.exists():
            raise SurveyError(f"Select a new output folder: {a.out}")
        if a.dwg == "required" and oda_path(a.oda) is None:
            raise SurveyError("DWG requires a local ODA File Converter. Provide --oda or use --dwg off.")
    if a.command in ("run", "survey"):
        if a.command == "run" and not a.work:
            a.work = a.out.with_name(a.out.name + "_work")
        if a.work.exists():
            raise SurveyError(
                f"Work folder already exists. Reuse with 'sitecad build' or choose a fresh --work: {a.work}"
            )
        if a.work.is_relative_to(a.photos) or (a.command == "run" and a.out.is_relative_to(a.photos)):
            raise SurveyError("Keep survey cache and drawings outside the raw photo folder.")
        if a.command == "run" and (a.out.is_relative_to(a.work) or a.work.is_relative_to(a.out)):
            raise SurveyError("Separate output and work directories are required.")
        print("Indexing photos locally", flush=True)
        frames, skipped = inventory(a.photos)
        print(
            f"{len(frames)} distinct photos. Positioned: {sum(f.enu is not None for f in frames)}. Skipped: {len(skipped)}",
            flush=True,
        )
        a.work.mkdir(parents=True)
        dump_json(
            a.work / "inventory.json",
            {"station": a.station or "SITE-01", "frames": [f.public() for f in frames], "skipped": skipped},
        )
        if a.command == "run" and a.reviewed:
            from .reviewed import import_survey

            site = import_survey(a.reviewed, frames, a.station or a.reviewed.name)
            return deliver(site, a.out, a.dwg, a.oda)
        if len(frames) < 3:
            raise SurveyError("At least three distinct overlapping images are needed for SfM.")
        from .sfm import reconstruct, save_reconstruction

        prepare_images(a.photos, frames, a.work / "images", a.max_side)
        sparse = reconstruct(frames, a.work, a.threads, a.features, a.exhaustive)
        save_reconstruction(sparse, frames, a.work)
        print("Local review:", a.work / "review.html", flush=True)
        if a.command == "survey":
            return
    if a.command in ("build", "run"):
        from .survey import survey_site

        name = a.station or load_json(a.work / "inventory.json")["station"]
        print("Computing local metric geometry", flush=True)
        site = survey_site(
            a.work, name, getattr(a, "marks", None), a.pairs, not a.no_panels, a.gnss_tolerance
        )
        print("Photo estimates require review. Inspect", a.work / "review.html", flush=True)
    elif a.command == "draw":
        site = load_json(a.site)
    elif a.command == "demo":
        from .demo import synthetic

        site = synthetic(a.station or "DEMO-01")
    else:
        raise SurveyError("Unsupported operation")
    return deliver(site, a.out, a.dwg, a.oda)


def main(argv=None):
    a = setup().parse_args(argv)
    try:
        run_command(a)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, ImportError) as err:
        print(f"SiteCAD: {err}", file=sys.stderr)
        if getattr(a, "work", None) and (a.work / "review.html").is_file():
            print(
                "Survey preserved. Open",
                a.work / "review.html",
                "then use 'sitecad build'.",
                file=sys.stderr,
            )
        return 2
    return 0
