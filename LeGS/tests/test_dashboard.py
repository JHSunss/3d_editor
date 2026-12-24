"""Dashboard tests use temporary fixtures only. No synthetic number is a benchmark result."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from dashboard import snapshot, publish, read_layout, MARK, TEMPLATE, propose
from freeze import digest, write_json, PROTOCOL
from run_one import COLUMNS
from suite import METHOD_ORDER, report, folder


def fixture_rows():
    """Deterministic input for validation and inconsistency checks."""
    rows = []
    for i, scene in enumerate(read_layout()):
        for j, m in enumerate(METHOD_ORDER):
            roi = (
                21
                + (i % 4) / 2
                + [0, 0.52, 0.4, 0.02, -0.041, -0.11][j]
                + (-0.6 if i % 5 == 3 and j == 1 else 0)
            )
            rows.append(
                dict(
                    scenario=scene["id"],
                    group=scene["group"],
                    mode="baseline" if not j else "A",
                    method=m,
                    stage1_src="toy",
                    stage1_md5=f"{i+21:032x}",
                    resolution=2,
                    iters=30000,
                    seed=0,
                    psnr=21,
                    ssim=0.8,
                    lpips=0.18,
                    roi_psnr=roi,
                    roi_ssim=0.84 + j * 0.001,
                    roi_lpips=0.18 - j * 0.0005,
                    mask_psnr=20.8,
                    dilution=roi - 21,
                    gaussians=1250000 + i * 100000 + j,
                    train_min=18 + i + j,
                    peak_mem_gb=12.85,
                    model_mb=450 + j * 18,
                    render_s_per_frame=0.093,
                    status="ok",
                    notes="",
                )
            )
    return rows


def page_data(path):
    return json.loads(
        path.read_text(encoding="utf-8").split(MARK.split("{}")[0], 1)[1].split("</script>", 1)[0]
    )


def mock_study(root):
    """Only test a manifest, archived score file and small synthetic GT patches."""
    manifest = root / "manifest"
    manifest.mkdir(parents=True)
    rows = fixture_rows()
    status = {}
    write_json(manifest / "protocol.json", PROTOCOL)
    with (manifest / "scenarios.tsv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["scenario", "group", "stage1", "photos", "flights"])
        for r in rows[::6]:
            n = r["scenario"]
            w.writerow([n, r["group"], root / "stage" / n, root / "raw" / n, "height4"])
            meta = manifest / n
            status[n] = dict(status="ok", stage1_md5=r["stage1_md5"], partition="height4")
            write_json(meta / "manifest.json", status[n])
            write_json(
                meta / "test_index.json",
                dict(train=["train.jpg"], test=["fixture.jpg"], size_at_res2={"fixture.jpg": [96, 72]}),
            )
    write_json(manifest / "status.json", status)
    for j, r in enumerate(rows):
        n, m = r["scenario"], r["method"]
        base = folder(root, n, "official")
        dest = folder(root, n, m)
        card = dict(
            **r,
            manifest_sha256=digest(manifest / n / "manifest.json"),
            evaluator="fixture",
            official="test",
            roi_photos="placeholder",
            fields_sha256="fixture",
        )
        if m != "official":
            card["baseline"] = str(base)
            card["baseline_card_sha256"] = digest(base / "run_card.json")
        write_json(dest / "run_card.json", card)
        if n == "tower1":
            for kind in ("renders", "gt"):
                p = dest / "model/test/ours_30000" / kind / "00000.png"
                p.parent.mkdir(parents=True)
                im = Image.new("RGB", (96, 72), (21 + j * 12 if kind == "renders" else 100, 140, 185))
                im.save(p)
    (root / "review.tsv").write_text(
        "scenario\timage\tlabel\tx\ty\tw\th\ntower1\tfixture.jpg\tfixture\t6\t9\t60\t48\n",
        encoding="utf8",
    )


class Dashboard(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.rows = fixture_rows()

    def test_empty_partial_and_complete(self):
        self.assertEqual(TEMPLATE.read_text(encoding="utf8").count(MARK), 1)
        data = snapshot([], read_layout(), label="layout")
        self.assertEqual(len(data["rows"]), 96)
        self.assertEqual({r["status"] for r in data["rows"]}, {"not_run"})
        data = snapshot(self.rows[:2], read_layout())
        self.assertEqual(sum(r["status"] == "ok" for r in data["rows"]), 2)
        full = snapshot(self.rows)
        self.assertEqual(len(full["rows"]), 96)
        self.assertNotIn("stage1_src", full["rows"][0])

    def test_status_and_script_escaping(self):
        self.rows[1].update(status="failed", notes='bad </script><img src=x onerror=alert(1)> & "')
        report_data = snapshot(self.rows)
        output = self.root / "report.html"
        publish(report_data, output)
        self.assertNotIn("<img src=x", output.read_text(encoding="utf8"))
        self.assertEqual(page_data(output), report_data)
        self.assertNotIn("roi_psnr", report_data["rows"][1])

    def test_bad_protocol_rejected(self):
        for key, bad in (
            ("seed", 1),
            ("resolution", 1),
            ("iters", 7000),
            ("mode", "B"),
            ("roi_psnr", float("inf")),
            ("stage1_md5", "1" * 32),
            ("dilution", 23),
            ("roi_lpips", -0.1),
            ("status", "success"),
        ):
            rows = fixture_rows()
            rows[1][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                snapshot(rows)
        with self.assertRaises(ValueError):
            snapshot(self.rows + [self.rows[2]])
        with self.assertRaises(ValueError):
            snapshot(self.rows[1:])
        with self.assertRaises(ValueError):
            snapshot(self.rows[:-6])

    def test_rebuild_keeps_crops_after_archiving(self):
        mock_study(self.root)
        propose(self.root)
        self.assertEqual(len((self.root / "review_candidates.tsv").read_text().splitlines()), 17)
        report(self.root)
        output = self.root / "index.html"
        data = page_data(output)
        self.assertEqual(data["source"], "run_cards")
        self.assertEqual(set(data["views"][0]["pictures"]), {"gt", *METHOD_ORDER})
        self.assertEqual(len(data["rows"]), 96)
        for p in self.root.rglob("00000.png"):
            p.unlink()
        report(self.root)
        self.assertEqual(data["views"], page_data(output)["views"])
        last = output.read_bytes()
        (self.root / "review.tsv").write_text("changed", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "plan changed"):
            report(self.root)
        self.assertEqual(last, output.read_bytes())

    def test_finish_partial_failures_and_repair(self):
        from finish import finish
        from collect import METRICS

        mock_study(self.root)
        trial = folder(self.root, "tower1", "v1")
        ref = folder(self.root, "tower1", "official")
        fields = self.root / "fields.json"
        write_json(fields, {k: "measurements.json#/" + k for k in METRICS})
        for m in METHOD_ORDER:
            file = folder(self.root, "tower1", m) / "run_card.json"
            card = json.loads(file.read_bytes())
            card["fields_sha256"] = digest(fields)
            if m != "official":
                card["baseline_card_sha256"] = digest(ref / "run_card.json")
            if m == "v1":
                card.update(status="await_metrics", model=str(trial / "model"))
            write_json(file, card)
        actual = trial / "model/measurements.json"
        write_json(actual, {k: self.rows[1][k] for k in METRICS if k != "mask_psnr"})
        with self.assertRaises(KeyError):
            finish(self.root, "tower1", "v1", fields)
        data = page_data(self.root / "index.html")
        self.assertEqual(sum(r["status"] == "ok" for r in data["rows"]), 95)
        self.assertIn("mask_psnr", data["rows"][1]["notes"])
        write_json(actual, {k: self.rows[1][k] for k in METRICS})
        finish(self.root, "tower1", "v1", fields)
        data = page_data(self.root / "index.html")
        self.assertEqual(sum(r["status"] == "ok" for r in data["rows"]), 96)
        self.assertEqual(json.loads((self.root / "index.json").read_bytes()), data)
        self.assertEqual(data["rows"][1]["roi_psnr"], self.rows[1]["roi_psnr"])

    def test_no_unmatched_gt(self):
        mock_study(self.root)
        path = folder(self.root, "tower1", "v1") / "model/test/ours_30000/gt/00000.png"
        Image.new("RGB", (96, 72), "black").save(path)
        with self.assertRaisesRegex(ValueError, "ground truth"):
            report(self.root)

    def test_supplements_separate(self):
        mock_study(self.root)
        for k, rows in [
            ("repeats.csv", [{**self.rows[1], "seed": n} for n in (1, 2)]),
            (
                "modeB.csv",
                [
                    {
                        **self.rows[0],
                        "method": "sfm-test",
                        "mode": "B",
                        "reg_rate": 0.95,
                        "sparse_points": 103,
                        "reproj_px": 0.45,
                        "sfm_min": 7.0,
                    }
                ],
            ),
        ]:
            with (self.root / k).open("w", encoding="utf8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=COLUMNS)
                w.writeheader()
                w.writerows(rows)
        (self.root / "observations.tsv").write_text(
            "scenario\tmethod\tretries\tfinding\taction\ntower1\tv1\t1\tfixture\tcheck\n", encoding="utf8"
        )
        report(self.root)
        page = page_data(self.root / "index.html")
        self.assertEqual(len(page["rows"]), 96)
        self.assertEqual(len(page["checks"]), 1)
        self.assertEqual(len(page["triplets"]), 1)
        self.assertEqual(len(page["notes"]), 1)
        self.assertEqual(len((self.root / "results/results.csv").read_text().splitlines()), 97)


if __name__ == "__main__":
    unittest.main()
