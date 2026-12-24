"""Create per-scene manifests or summarize the complete primary matrix without dispatch."""
import argparse
import csv
import math
import re
import statistics
from pathlib import Path

from collect import METRICS, EFFICIENCY
from freeze import METHODS, PROTOCOL, freeze, check, read_json, write_json, digest, separate
from run_one import COLUMNS, match_baseline

GROUPS = {"tower": 4, "roof": 6, "overseas": 6}
SCORES = METRICS + ("dilution",)
METHOD_ORDER = ("official", *METHODS)


def table(filename):
    with filename.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    check(len(rows) == 16 and len({r["scenario"] for r in rows}) == 16, "Expected 16 unique scenarios")
    check(
        len({Path(r["stage1"]).resolve() for r in rows}) == 16,
        "Resolve duplicate Stage1 paths before comparing scenes",
    )
    for group, count in GROUPS.items():
        check(sum(r["group"] == group for r in rows) == count, "Wrong scene count in " + group)
    for row in rows:
        key = row["scenario"]
        check(
            key not in (".", "..") and re.fullmatch(r"[\w .-]+", key) and key.strip() == key,
            "Use a safe, unique scenario identifier",
        )
        for k in ("photos", "stage1", "flights"):
            check(
                row[k] and (k == "flights" and row[k] == "height4" or Path(row[k]).is_absolute()),
                "Expected explicit absolute paths or an agreed height4 grouping",
            )
    return rows


def prepare(root, filename):
    rows = table(filename)
    manifest = root / "manifest"
    for r in rows:
        separate(root, r["stage1"], r["photos"])
    manifest.mkdir(exist_ok=False, parents=True)
    (manifest / "scenarios.tsv").write_bytes(filename.read_bytes())
    write_json(manifest / "protocol.json", PROTOCOL)
    status = {}
    with (manifest / "stage1_md5.tsv").open("wb") as f:
        for r in rows:
            key = r["scenario"]
            try:
                flights = None if r["flights"] == "height4" else Path(r["flights"])
                dest = manifest / key
                data = freeze(r["stage1"], r["photos"], dest, key, r["group"], flights)
                status[key] = data
                for line in (dest / "stage1_md5.tsv").read_bytes().splitlines(keepends=True):
                    f.write(key.encode() + b"\t" + line)
            except Exception as e:
                status[key] = dict(status="failed", notes=str(e))
            print(key, status[key]["status"])
    write_json(manifest / "status.json", status)
    check(
        all(x["status"] == "ok" for x in status.values()), "Review manifest/status.json before starting"
    )


def folder(root, key, method):
    return (root / "baseline" if method == "official" else root / "modeA" / method) / key


def rows_for(root):
    manifest = root / "manifest"
    check(read_json(manifest / "protocol.json") == PROTOCOL, "Protocol mismatch")
    status = read_json(manifest / "status.json")
    rows = []
    for case in table(manifest / "scenarios.tsv"):
        key = case["scenario"]
        data = status[key]
        for method in METHOD_ORDER:
            path = folder(root, key, method)
            line = dict(
                group=case["group"],
                scenario=key,
                method=method,
                stage1_src=case["stage1"],
                stage1_md5=data.get("stage1_md5", ""),
                resolution=2,
                iters=30000,
                seed=0,
                mode="baseline" if method == "official" else "A",
            )
            reason = data.get("blocked", {}).get(method) or data.get("notes", "")
            if not (path / "run_card.json").is_file():
                line.update(status="blocked" if reason else "not_run", notes=reason or "Missing run card")
            else:
                try:
                    card = read_json(path / "run_card.json")
                    for k in (
                        "scenario",
                        "method",
                        "group",
                        "mode",
                        "resolution",
                        "iters",
                        "seed",
                        "stage1_md5",
                    ):
                        check(card[k] == line[k], "Mismatched field " + k)
                    check(
                        card["manifest_sha256"] == digest(manifest / key / "manifest.json"),
                        "Stale snapshot or protocol",
                    )
                    if card["status"] == "ok":
                        if method != "official":
                            base = folder(root, key, "official")
                            check(
                                match_baseline(base, card) == card["baseline_card_sha256"],
                                "Stale baseline",
                            )
                            check(
                                read_json(base / "run_card.json")["fields_sha256"]
                                == card["fields_sha256"],
                                "Non-matching evaluators",
                            )
                        for k in SCORES + EFFICIENCY:
                            check(math.isfinite(card[k]), "Non-finite value " + k)
                        line.update({k: card[k] for k in SCORES + EFFICIENCY})
                    line.update(status=card["status"], notes=card.get("notes", ""))
                except Exception as e:
                    line.update(status="invalid", notes=str(e))
            rows.append(line)
    # Quarantine only the invalid task. Preserve the other scenes for diagnosis.
    from dashboard import number, valid_md5

    usable = set()
    for r in rows:
        if r["status"] != "ok":
            continue
        try:
            check(valid_md5(r["stage1_md5"]), "Missing Stage1 digest")
            for k in SCORES + EFFICIENCY:
                number(r[k], k)
            check(abs(r["dilution"] - (r["roi_psnr"] - r["psnr"])) < 0.0002, "Incorrect dilution")
            if r["method"] == "official":
                usable.add(r["scenario"])
            else:
                check(r["scenario"] in usable, "Unusable official baseline")
        except (TypeError, ValueError) as exc:
            r.update(status="invalid", notes=str(exc))
            for k in SCORES + EFFICIENCY:
                r.pop(k, None)
    return rows


def summarize(rows):
    lines = [
        "# Stage2 · primary runs",
        "",
        "Each scene contributes one seed-0 value. Δ = method − same-scene Inria.",
        "Lower LPIPS is better. Timing includes I/O. No cross-group pooling.",
        "",
    ]
    baseline = {r["scenario"]: r for r in rows if r["method"] == "official" and r["status"] == "ok"}
    anomalies = []
    for group, number in GROUPS.items():
        lines.extend(
            [
                "## " + group,
                "",
                "|Method|Paired scenes|Metric|Mean|Median|Mean Δ|Median Δ|Wins|",
                "|---|---:|---|---:|---:|---:|---:|---:|",
            ]
        )
        for method in METHOD_ORDER:
            valid = [
                r
                for r in rows
                if r["group"] == group
                and r["method"] == method
                and r["status"] == "ok"
                and r["scenario"] in baseline
            ]
            if not valid:
                lines.append(f"|{method}|0/{number}|—|—|—|—|—|—|")
                continue
            for k in SCORES + EFFICIENCY:
                values = [r[k] for r in valid]
                deltas = [r[k] - baseline[r["scenario"]][k] for r in valid]
                direction = -1 if k in ("lpips", "roi_lpips", *EFFICIENCY) else 1
                win = sum(d * direction > 0 for d in deltas)
                display = "—" if method == "official" or k in ("dilution", "gaussians") else str(win)
                lines.append(
                    f"|{method}|{len(valid)}/{number}|{k}|{statistics.mean(values):.6f}|"
                    f"{statistics.median(values):.6f}|{statistics.mean(deltas):+.6f}|"
                    f"{statistics.median(deltas):+.6f}|{display}|"
                )
                if k in ("gaussians", "train_min"):
                    for r in valid:
                        if r[k] >= 2 * statistics.median(values):
                            anomalies.append(f"- {method} / {r['scenario']} / {k} >= 2x group median")
        lines.extend(
            [
                "",
                "|Scene|Method|" + "|".join("Δ " + k for k in SCORES) + "|",
                "|---|---|" + "---:|" * len(SCORES),
            ]
        )
        for r in rows:
            if r["group"] != group or r["status"] != "ok" or r["method"] == "official":
                continue
            ref = baseline[r["scenario"]]
            lines.append(
                f"|{r['scenario']}|{r['method']}|" + "|".join(f"{r[k]-ref[k]:+.6f}" for k in SCORES) + "|"
            )
        lines.append("")
    lines.extend(["## Exceptions", ""])
    anomalies += [
        f"- {r['method']} / {r['scenario']} / {r['status']} / {r['notes']}"
        for r in rows
        if r["status"] != "ok"
    ]
    lines.extend(anomalies or ["None."])
    lines.extend(
        [
            "",
            "## Interpretation still required",
            "",
            "Review fixed ROI crops, group failures, repetitions and seed variance. "
            "Attach 2–4 paired examples and command lines from run cards before sign-off.",
        ]
    )
    return "\n".join(lines) + "\n"


def report(root):
    """Read one coherent set of run cards per report; writers serialize on Linux."""
    from dashboard import atomic, publish, snapshot
    import io, os

    root = Path(root).resolve()
    target = root / "results"
    target.mkdir(exist_ok=True)
    with (target / ".refresh.lock").open("ab") as lock:
        if os.name == "posix":
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        rows = rows_for(root)
        data = snapshot(rows, root=root, label="run_cards")
        text = io.StringIO()
        writer = csv.DictWriter(text, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
        summary = summarize(rows)
        atomic(target / "results.csv", text.getvalue())
        atomic(target / "report_draft.md", summary)
        publish(data, root / "index.html")
        print("Validated", sum(r["status"] == "ok" for r in rows), "/", len(rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("freeze", "report"))
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--scenarios", type=Path)
    a = p.parse_args()
    if a.action == "freeze":
        check(a.scenarios, "Pass --scenarios")
        prepare(a.root, a.scenarios)
    else:
        report(a.root)
