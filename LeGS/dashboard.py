"""Generate a self-contained, auditable HTML snapshot for the 16-scene benchmark."""
from __future__ import annotations

import argparse
import base64
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import re

from PIL import Image
from collect import EFFICIENCY, METRICS
from freeze import atomic, check, digest, read_json
from run_one import COLUMNS

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "dashboard/index.html"
MARK = '<script type="application/json" id="experiment-data">{}</script>'
FIELDS = (*METRICS, "dilution", *EFFICIENCY)
STATUS = {"ok", "running", "not_run", "failed", "invalid", "blocked", "await_metrics", "paused"}
MAX_EMBED = 64 * 1024 * 1024
SCHEMA = "legs-16/1"


def text_table(path, columns, delimiter):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        check(reader.fieldnames == list(columns), "Unexpected columns in " + str(path))
        rows = list(reader)
    check(all(None not in r and None not in r.values() for r in rows), "Malformed table " + str(path))
    return rows


def cases_from_rows(rows):
    from suite import GROUPS

    groups = {}
    for row in rows:
        key = row["scenario"]
        check(
            isinstance(key, str)
            and key.strip() == key
            and 0 < len(key) <= 120
            and re.fullmatch(r"[\w .-]+", key)
            and key not in (".", ".."),
            "Invalid scene name",
        )
        check(groups.setdefault(key, row["group"]) == row["group"], "Scene assigned to multiple groups")
    check(
        len(groups) == 16 and all(list(groups.values()).count(k) == n for k, n in GROUPS.items()),
        "Provide the 4/6/6 layout, even if no measurements are available for some scenes",
    )
    return [dict(id=n, group=g) for group in GROUPS for n, g in groups.items() if g == group]


def read_layout(path=None):
    if path is None:
        path = HERE / "examples/scenarios.example.tsv"
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f, delimiter="\t")
        check({"scenario", "group"}.issubset(r.fieldnames or []), "Expected scenario and group columns")
        items = list(r)
    check(len(items) == 16, "Layout must have one row per scene")
    scenes = cases_from_rows(items)
    for scene in scenes:
        labels = {r.get("group_label", "").strip() for r in items if r["group"] == scene["group"]}
        check(len(labels) == 1, "Inconsistent group label")
        label = next(iter(labels))
        if label:
            check(re.fullmatch(r"[\w ·-]{1,16}", label), "Bad group label")
            scene["label"] = label
    return scenes


def valid_md5(s):
    return isinstance(s, str) and re.fullmatch(r"[a-fA-F0-9]{32}", s) is not None


def number(x, k):
    check(type(x) in (str, int, float), "Invalid metric " + k)
    v = float(x)
    check(math.isfinite(v), "Non-finite value for " + k)
    if k in ("ssim", "roi_ssim"):
        check(-1 <= v <= 1, "SSIM out of bounds")
    if k in ("lpips", "roi_lpips"):
        check(v >= 0, "Negative LPIPS")
    if k in EFFICIENCY:
        check(v > 0, "Non-positive efficiency field " + k)
    if k == "gaussians":
        check(v.is_integer(), "Gaussian count must be an integer")
        return int(v)
    return v


def check_method(r):
    from suite import METHOD_ORDER

    check(r["method"] in METHOD_ORDER, "Unsupported method " + r["method"])
    want = "baseline" if r["method"] == "official" else "A"
    check(r["mode"] == want, "Mode B belongs in the separate checks file")
    check(str(r["resolution"]) == "2" and str(r["iters"]) == "30000", "Only res2 / 30k is comparable")
    check(r["status"] in STATUS, "Unknown job status " + str(r["status"]))


def grid(rows, scenes, root=None):
    """Do not average unmatched baselines. Keep each unsuccessful row inspectable."""
    from suite import METHOD_ORDER, folder

    wanted = {s["id"]: s["group"] for s in scenes}
    items = {}
    for r in rows:
        check_method(r)
        n, m = r["scenario"], r["method"]
        check(n in wanted and wanted[n] == r["group"], "Unexpected scene or group " + n)
        check(str(r["seed"]) == "0", "Seed repeats must be recorded separately")
        check((n, m) not in items, "Duplicate primary result " + n + "/" + m)
        entry = dict(scenario=n, method=m, status=r["status"], notes=str(r.get("notes", ""))[:1600])
        md5 = r.get("stage1_md5", "")
        if valid_md5(md5):
            entry["md5"] = md5.lower()
        if entry["status"] == "ok":
            check(valid_md5(md5), "Missing Stage1 digest for " + n + "/" + m)
            for k in FIELDS:
                entry[k] = number(r.get(k), k)
            check(
                abs(entry["dilution"] - (entry["roi_psnr"] - entry["psnr"])) < 0.0002,
                "Mismatched ROI minus global PSNR for " + n + "/" + m,
            )
        if root is not None:
            path = folder(root, n, m) / "run_card.json"
            if path.is_file():
                try:
                    card = read_json(path)
                    ident = card.get("code", {})
                    entry["source"] = str(ident.get("commit") or ident.get("source_sha256") or "")[:40]
                    entry["card"] = digest(path)
                    entry["created"] = str(card.get("created_utc", ""))[:32]
                    entry["gpu"] = str(card.get("gpu", {}).get("visible", ""))[:12]
                    entry["phase"] = str((card.get("commands") or [{}])[-1].get("name", ""))[:32]
                    entry["frames"] = int(card.get("frames", 0))
                except (ValueError, AttributeError, TypeError, IndexError, OSError) as exc:
                    check(entry["status"] != "ok", "Unreadable successful run card: " + str(exc))
        items[n, m] = entry
    for s in scenes:
        n = s["id"]
        ref = items.get((n, "official"), {})
        for m in METHOD_ORDER:
            entry = items.setdefault((n, m), dict(scenario=n, method=m, status="not_run", notes=""))
            if entry["status"] == "ok":
                check(
                    ref.get("status") == "ok" and ref["md5"] == entry["md5"],
                    "Missing or mismatched official baseline for " + n + "/" + m,
                )
        if root is not None:
            meta = root / "manifest" / n
            try:
                split = read_json(meta / "test_index.json")
                info = read_json(meta / "manifest.json")
                s.update(
                    train=len(split["train"]),
                    test=len(split["test"]),
                    partition=info.get("partition", ""),
                    group_sizes=info.get("group_sizes", []),
                )
            except (OSError, ValueError, KeyError):
                pass
    return [items[s["id"], m] for s in scenes for m in METHOD_ORDER]


def png_bytes(im):
    buf = io.BytesIO()
    im.save(buf, format="PNG", compress_level=4)
    return buf.getvalue()


def encode_image(blob):
    return "data:image/png;base64," + base64.b64encode(blob).decode("ascii")


def propose(root):
    """List every test frame with its dimensions. Select windows on GT before scoring."""
    from suite import table

    path = root / "review_candidates.tsv"
    check(not path.exists(), "Refusing to replace candidate list")
    out = io.StringIO()
    writer = csv.writer(out, delimiter="\t", lineterminator="\n")
    writer.writerow(["scenario", "image", "width", "height", "test_png"])
    for r in table(root / "manifest/scenarios.tsv"):
        folder = root / "manifest" / r["scenario"]
        if not (folder / "test_index.json").is_file():
            continue
        split = read_json(folder / "test_index.json")
        for i, name in enumerate(split["test"]):
            writer.writerow([r["scenario"], name, *split["size_at_res2"][name], f"{i:05d}.png"])
    atomic(path, out.getvalue())
    print(path)


def read_views(root, scenes, items):
    """Cache lossless crops before renders are archived. Ignore all non-verified runs."""
    from suite import folder, METHOD_ORDER

    target = root / "results"
    plan = root / "review.tsv"
    lock = target / "review.sha256"
    if not plan.is_file():
        check(not lock.exists(), "Restore the frozen review.tsv. Last snapshot was not replaced.")
        return [], []
    plan_sha = digest(plan)
    if lock.exists():
        check(lock.read_text(encoding="ascii").strip() == plan_sha, "The review window plan changed")
    definitions = text_table(plan, ["scenario", "image", "label", "x", "y", "w", "h"], "\t")
    check(0 < len(definitions) <= 64, "Select between one and 64 review windows")
    chosen = {s["id"] for s in scenes}
    pairs = {(r["scenario"], r["method"]): r for r in items if r["status"] == "ok"}
    cache = target / "review_cache"
    seen = set()
    views = []
    warnings = []
    total = 0
    for index, r in enumerate(definitions):
        n = r["scenario"]
        check(n in chosen, "Unknown review scene")
        mdir = root / "manifest" / n
        split = read_json(mdir / "test_index.json")
        name = r["image"]
        check(name in split["test"] and Path(name).name == name, "Review rows must name a held-out image")
        png = f'{split["test"].index(name):05d}.png'
        W, H = split["size_at_res2"][name]
        x, y, w, h = [int(r[k]) for k in ("x", "y", "w", "h")]
        check(
            x >= 0 and y >= 0 and 0 < w <= 768 and 0 < h <= 768 and x + w <= W and y + h <= H,
            "Review window exceeds res2 frame or 768 px",
        )
        check(r["label"].strip() and len(r["label"]) <= 90, "Supply a short review label")
        ref = (n, name, x, y, w, h)
        check(ref not in seen, "Duplicate crop")
        seen.add(ref)
        lid = hashlib.sha256(
            (plan_sha + str(index) + digest(mdir / "manifest.json")).encode()
        ).hexdigest()[:20]
        entry = dict(scenario=n, label=r["label"], image=name, rect=[x, y, w, h], pictures={})
        for m in METHOD_ORDER:
            rec = pairs.get((n, m))
            if not rec:
                continue
            base = folder(root, n, m) / "model/test/ours_30000"
            gt = base / "gt" / png
            rgb = base / "renders" / png
            paths = {"gt": cache / lid / "gt.png", m: cache / lid / (m + "-" + rec["card"][:16] + ".png")}
            if gt.is_file() and rgb.is_file():
                data = {}
                for k, p in (("gt", gt), (m, rgb)):
                    with Image.open(p) as img:
                        check(img.size == (W, H), "Review resolution changed")
                        data[k] = png_bytes(img.convert("RGB").crop((x, y, x + w, y + h)))
                for k, b in data.items():
                    if paths[k].exists():
                        with Image.open(paths[k]) as im, Image.open(io.BytesIO(b)) as other:
                            check(
                                im.size == other.size and im.convert("RGB").tobytes() == other.tobytes(),
                                "Changed crop or mismatched ground truth for " + n + "/" + m,
                            )
                    else:
                        atomic(paths[k], b)
            if not all(p.is_file() for p in paths.values()):
                warnings.append(dict(scenario=n, method=m, reason="缺少已归档的对照图 · " + r["label"]))
                continue
            for k, p in paths.items():
                if k not in entry["pictures"]:
                    b = p.read_bytes()
                    check(b.startswith(b"\x89PNG\r\n\x1a\n"), "Invalid cached PNG")
                    total += len(b)
                    check(
                        total <= MAX_EMBED,
                        "Review crops exceed 64 MiB. Keep a smaller fixed plan in a new report.",
                    )
                    entry["pictures"][k] = encode_image(b)
        views.append(entry)
    if not lock.exists():
        atomic(lock, plan_sha + "\n")
    return views, warnings


def supplements(root, items):
    """Keep off-primary runs separate. Only complete matched seed triplets enter variance."""
    from suite import METHOD_ORDER

    primary = {(r["scenario"], r["method"]): r for r in items}
    groups = {s["id"]: s["group"] for s in read_layout(root / "manifest/scenarios.tsv")}
    extra = {}
    checks = []
    events = []
    repeat_path = root / "repeats.csv"
    if repeat_path.is_file():
        for row in text_table(repeat_path, COLUMNS, ","):
            check_method(row)
            n, m, seed = row["scenario"], row["method"], row["seed"]
            key = (n, m, seed)
            check(groups.get(n) == row["group"], "Seed repeat group mismatch")
            check(
                seed in ("1", "2") and key not in extra and (n, m) in primary,
                "Unknown or duplicate repeat",
            )
            if row["status"] != "ok":
                events.append(
                    dict(
                        scenario=n,
                        method=m,
                        reason="种子 " + seed + " · " + row["status"] + " " + row["notes"][:240],
                    )
                )
                extra[key] = None
                continue
            base = primary[n, m]
            check(
                base["status"] == "ok" and row["stage1_md5"].lower() == base["md5"],
                "Seed repeat snapshot mismatch",
            )
            extra[key] = {k: number(row[k], k) for k in FIELDS}
            check(
                abs(extra[key]["dilution"] - (extra[key]["roi_psnr"] - extra[key]["psnr"])) < 0.0002,
                "Inconsistent dilution in repeat",
            )
    triplets = []
    for (n, m), row in primary.items():
        pair = [extra.get((n, m, str(i))) for i in (1, 2)]
        if all(pair):
            triplets.append(
                dict(scenario=n, method=m, values={k: [row[k], pair[0][k], pair[1][k]] for k in FIELDS})
            )
        elif any((n, m, i) in extra for i in ("1", "2")):
            events.append(dict(scenario=n, method=m, reason="三种子结果不完整，未计算标准差"))
    b_path = root / "modeB.csv"
    if b_path.is_file():
        for r in text_table(b_path, COLUMNS, ","):
            n = r["scenario"]
            check(groups.get(n) == r["group"], "Stage1 check group mismatch")
            check(
                r["mode"] == "B" and (n, "official") in primary and r["method"] not in METHOD_ORDER,
                "Mode B needs a separate Stage1 method ID",
            )
            check(
                [r[k] for k in ("resolution", "iters", "seed")] == ["2", "30000", "0"],
                "Unexpected B protocol",
            )
            check(r["status"] in STATUS, "Unexpected B status")
            check(
                not any(x["scenario"] == n and x["method"] == r["method"] for x in checks),
                "Duplicate mode B",
            )
            check(bool(r["method"].strip()), "Missing Stage1 method name")
            b = dict(scenario=n, method=r["method"], status=r["status"], notes=r["notes"][:450])
            if r["status"] == "ok":
                check(valid_md5(r["stage1_md5"]), "Missing B snapshot hash")
                ref = primary[n, "official"]
                check(ref["status"] == "ok", "Missing official denominator for mode B")
                for k in ("reg_rate", "sparse_points", "reproj_px", "sfm_min", "psnr", "roi_psnr"):
                    b[k] = number(r[k], k)
                check(
                    0 <= b["reg_rate"] <= 1
                    and b["sparse_points"] > 0
                    and b["reproj_px"] >= 0
                    and b["sfm_min"] >= 0,
                    "Check the Stage1 statistics",
                )
                if r["gps_residual_m"]:
                    b["gps_residual_m"] = number(r["gps_residual_m"], "gps_residual_m")
                b["roi_change"] = b["roi_psnr"] - ref["roi_psnr"]
            checks.append(b)
    notes_path = root / "observations.tsv"
    notes = []
    if notes_path.is_file():
        for r in text_table(notes_path, ["scenario", "method", "retries", "finding", "action"], "\t"):
            key = (r["scenario"], r["method"])
            check(key in primary and r["retries"].isdigit(), "Unrecognized observation")
            check(not any((x["scenario"], x["method"]) == key for x in notes), "Duplicate observation")
            notes.append(
                dict(
                    scenario=key[0],
                    method=key[1],
                    retries=int(r["retries"]),
                    finding=r["finding"][:500],
                    action=r["action"][:500],
                )
            )
    return dict(triplets=triplets, checks=checks, notes=notes), events


def snapshot(rows, scenes=None, root=None, label="CSV"):
    if root is not None and scenes is None:
        scenes = read_layout(root / "manifest/scenarios.tsv")
    scenes = cases_from_rows(rows) if scenes is None else scenes
    items = grid(rows, scenes, root)
    data = dict(
        schema=SCHEMA,
        created=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        scenes=scenes,
        rows=items,
        source=label,
        views=[],
        alerts=[],
        notes=[],
        triplets=[],
        checks=[],
    )
    if root:
        data["views"], data["alerts"] = read_views(root, scenes, items)
        extras, warn = supplements(root, items)
        data.update(extras)
        data["alerts"].extend(warn)
    return data


def encoded(data):
    return (
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
        .replace("\u2028", r"\u2028")
        .replace("\u2029", r"\u2029")
    )


def publish(data, out):
    out = Path(out)
    check(
        out.suffix.lower() == ".html" and out.resolve() != TEMPLATE.resolve(),
        "Choose a separate HTML output",
    )
    template = TEMPLATE.read_text(encoding="utf-8")
    check(template.count(MARK) == 1, "Dashboard template marker is absent")
    body = encoded(data)
    html = template.replace(MARK, MARK.replace("{}", body))
    atomic(out.with_suffix(".json"), body + "\n")
    atomic(out, html)
    print("HTML", out, "·", sum(r["status"] == "ok" for r in data["rows"]), "/ 96")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--root", type=Path, help="Refresh a complete study from its run cards")
    modes.add_argument("--candidates", type=Path, help="List held-out photo names for a frozen root")
    modes.add_argument(
        "--csv", type=Path, help="Create a portable report from the 29-column primary table"
    )
    modes.add_argument("--empty", action="store_true", help="Create an empty 96-cell study")
    p.add_argument("--layout", type=Path, help="TSV with scenario, group. Needed for a partial CSV.")
    p.add_argument("--out", type=Path, help="Portable .html output for --empty/--csv")
    a = p.parse_args()
    if a.root or a.candidates:
        check(not a.out and not a.layout, "Root snapshots use the frozen manifest")
        if a.root:
            from suite import report

            report(a.root)
        else:
            propose(a.candidates)
    else:
        check(a.out, "Provide --out PATH.html")
        if a.empty:
            data = snapshot([], read_layout(a.layout), label="layout")
        else:
            rows = text_table(a.csv, COLUMNS, ",")
            data = snapshot(rows, read_layout(a.layout) if a.layout else None)
        publish(data, a.out)
