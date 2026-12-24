"""Validate one completed run and refresh the shared report, including on failure."""
import argparse
from pathlib import Path

from collect import collect
from freeze import check, read_json, write_json
from suite import METHOD_ORDER, folder, report, table


def finish(root, scenario, method, fields):
    root = root.resolve()
    names = {r["scenario"] for r in table(root / "manifest/scenarios.tsv")}
    check(scenario in names and method in METHOD_ORDER, "Choose a frozen trial")
    trial = folder(root, scenario, method)
    check(trial.resolve().is_relative_to(root), "Run must remain in the writable study directory")
    cardfile = trial / "run_card.json"
    try:
        card = read_json(cardfile)
        check(card["method"] == method and card["scenario"] == scenario, "Mismatched run path")
        check(
            card["status"] in {"ok", "await_metrics"},
            f'Run is {card["status"]}. See the preserved run card and logs.',
        )
        try:
            record = collect(trial, fields)
        except (ValueError, KeyError, OSError, TypeError, IndexError) as exc:
            if card["status"] == "await_metrics":
                card["notes"] = "指标校验未通过 " + str(exc)[:500]
                write_json(cardfile, card)
            raise
        print("Collected", scenario, method, record["status"])
    finally:
        report(root)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", required=True, type=Path)
    cli.add_argument("--scenario", required=True)
    cli.add_argument("--method", required=True, choices=METHOD_ORDER)
    cli.add_argument("--fields", required=True, type=Path)
    args = cli.parse_args()
    finish(args.root, args.scenario, args.method, args.fields)
