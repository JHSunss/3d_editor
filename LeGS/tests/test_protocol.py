import csv
import random
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from freeze import freeze, verify, read_json, write_json, stage_manifest, METHODS
from methods.panel import panels, decide, guard_rule
from methods.v5.schedule import slots
from methods.v5.camera_plan import choose
from tests.fixture import fixture
from run_one import baseline_view, check_artifacts, match_baseline, COLUMNS
from collect import collect, METRICS, EFFICIENCY
from suite import summarize, rows_for, GROUPS


class Fixtures(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.root, self.photos, self.names = fixture(self.base, points=32)
        self.out = self.base / "manifest"

    def make(self):
        status = freeze(self.root, self.photos, self.out, "toy", "tower")
        self.assertEqual(status["status"], "ok")
        return verify(self.out, "v1")[1]

    def test_non_divisible_holdout_no_test_gps(self):
        before = stage_manifest(self.root)
        plan = self.make()
        self.assertEqual(plan.split["test"], self.names[::8])
        self.assertEqual(len(plan.by_name), 63)
        self.assertEqual(len(plan.probes), 24)
        for method in METHODS:
            verify(self.out, method)
        self.assertEqual(stage_manifest(self.root), before)
        self.assertFalse((self.root / "sparse/0/points3D.ply").exists())

    def test_explicit_flights(self):
        flights = self.base / "flights.csv"
        counts = [0] * 4
        with flights.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["image", "raw", "group", "order", "probe"])
            for j, n in enumerate(self.names):
                if j % 8:
                    g = 4 * j // len(self.names)
                    w.writerow([n, n, g, j, int(counts[g] < 6)])
                    counts[g] += 1
        data = freeze(self.root, self.photos, self.out, "toy", "tower", flights)
        self.assertEqual(data["partition"], "flight_csv")
        plan = verify(self.out, "v4")[1]
        self.assertTrue(all(1 <= k <= 73 and (k - 1) % 8 for k in plan.probes))
        self.assertEqual(len(plan.probes), 24)

    def test_modified_snapshot(self):
        self.make()
        (self.root / "sparse/0/points3D.ply").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Stage1 changed"):
            verify(self.out, "v1")

    def test_modified_manifest(self):
        self.make()
        (self.out / "test_index.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Manifest changed"):
            verify(self.out, "official")

    def test_refuse_output_overlap_and_reuse(self):
        with self.assertRaises(ValueError):
            freeze(self.root, self.photos, self.root / "wrong", "toy", "tower")
        self.make()
        with self.assertRaises(ValueError):
            freeze(self.root, self.photos, self.out, "toy", "tower")

    def test_no_silent_fallback(self):
        (self.photos / self.names[1]).unlink()
        info = freeze(self.root, self.photos, self.out, "toy", "tower")
        self.assertEqual(set(info["blocked"]), set(METHODS))
        verify(self.out, "official")
        for key in METHODS:
            with self.assertRaisesRegex(ValueError, "photo"):
                verify(self.out, key)

    def test_baseline_shadow(self):
        self.make()
        before = stage_manifest(self.root)
        view = baseline_view(self.root, self.base / "isolated")
        self.assertTrue((view / "images" / self.names[0]).is_file())
        (view / "sparse/0/points3D.ply").write_bytes(b"local")
        self.assertEqual(before, stage_manifest(self.root))

    def test_artifacts_check_gt_order_and_resolution(self):
        plan = self.make()
        out = self.base / "output"
        ply = out / "point_cloud/iteration_30000/point_cloud.ply"
        ply.parent.mkdir(parents=True)
        ply.write_bytes(b"ply\nformat ascii 1.0\nelement vertex 1\nend_header\n")
        cfg = out / "cfg_args"
        cfg.write_text("Namespace(resolution=2, eval=True, llffhold=8)")
        for d in ("renders", "gt"):
            target = out / "test/ours_30000" / d
            target.mkdir(parents=True)
            for j, n in enumerate(plan.split["test"]):
                with Image.open(self.root / "images" / n) as im:
                    im.resize((99, 67)).save(target / f"{j:05d}.png")
        self.assertEqual(check_artifacts(out, self.root, plan.split)["frames"], 10)
        Image.new("RGB", (99, 67)).save(target / "00000.png")
        with self.assertRaisesRegex(ValueError, "Ground truth"):
            check_artifacts(out, self.root, plan.split)
        cfg.write_text("Namespace(resolution=1, eval=True, llffhold=8)")
        with self.assertRaisesRegex(ValueError, "cfg_args"):
            check_artifacts(out, self.root, plan.split)

    def test_panels(self):
        plan = self.make()
        for step in range(3100, 15000, 100):
            score, guard = panels(plan.pool, step)
            self.assertEqual((len(score), len(guard)), (24, 8))
            self.assertTrue(set(score).isdisjoint(guard))
            self.assertTrue(plan.probes.isdisjoint(score + guard))
            self.assertTrue(set(score + guard) <= plan.group_by_id.keys())

    def test_focus_coverage(self):
        plan = self.make()
        ids = sorted(set(plan.group_by_id) - plan.probes)
        rand = np.random.default_rng(87)
        area = rand.random((len(ids), 2000)) * 5
        detail = area * rand.random(area.shape)
        directions = rand.integers(24, size=area.shape)
        data = choose(3050, ids, area, detail, directions, plan)
        chosen = data["arms"]["D"]
        self.assertEqual(len(set(chosen)), 25)
        self.assertTrue(plan.probes.isdisjoint(chosen))
        self.assertTrue(all(3 <= n <= 9 for n in data["audits"]["D"]["ring_counts"]))
        ids[0] = min(plan.probes)
        with self.assertRaises(ValueError):
            choose(3050, ids, area, detail, directions, plan)

    def test_focus_keeps_nominal_stream(self):
        plan = self.make()
        order = list(plan.group_by_id)
        rng = random.Random(11)
        rng.shuffle(order)
        stack = order[:13]
        state = rng.getstate()
        original = random.getstate()
        stream, policy, focus = slots(order, stack, plan.probes, order, state)
        self.assertEqual(random.getstate(), original)
        self.assertEqual(len(focus), 6725)
        self.assertEqual(len(policy), 119)
        for i in range(3051, 30001):
            if not stack:
                stack = order.copy()
            self.assertEqual(stream[i], stack.pop(rng.randint(0, len(stack) - 1)))
            if i in policy:
                self.assertEqual(policy[i], rng.sample(order, 10))
            if i in focus:
                self.assertNotIn(stream[i], plan.probes)
        for i in range(3051, 29951, 100):
            self.assertEqual([focus[k] for k in range(i, i + 100) if k in focus], list(range(25)))


class Comparisons(unittest.TestCase):
    def test_guard_rejects_single_view(self):
        scores = np.zeros((24, 3, 9, 3))
        scores[0, 0, 1] = [1, 1, 1]
        scores[:, 1, 2] = [1, 1, 1]
        result, _ = decide(scores, 3)
        self.assertEqual(result.tolist(), [0, 2, 0])
        joint = np.zeros((8, 2))
        joint[:2] = 1
        self.assertFalse(guard_rule(joint)["accepted"])
        joint[2:4] = 1
        self.assertTrue(guard_rule(joint)["accepted"])

    def test_no_invented_mask(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            model = p / "model"
            model.mkdir()
            fields = p / "mapping.json"
            write_json(fields, {k: f"stats.json#/{k}" for k in METRICS})
            card = dict(
                status="await_metrics", mode="baseline", model=str(model), **{k: 1.0 for k in EFFICIENCY}
            )
            write_json(p / "run_card.json", card)
            stats = {k: 1.0 for k in METRICS if k != "mask_psnr"}
            stats["psnr"] = 23.0
            stats["roi_psnr"] = 25.0
            write_json(model / "stats.json", stats)
            with self.assertRaises(KeyError):
                collect(p, fields)
            self.assertEqual(read_json(p / "run_card.json")["status"], "await_metrics")
            stats["mask_psnr"] = 22.0
            write_json(model / "stats.json", stats)
            self.assertEqual(collect(p, fields)["dilution"], 2.0)
            self.assertEqual(collect(p, fields)["status"], "ok")

    def test_missing_rows_and_groups(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            m = p / "manifest"
            m.mkdir()
            from freeze import PROTOCOL

            write_json(m / "protocol.json", PROTOCOL)
            states = {}
            with (m / "scenarios.tsv").open("w", newline="") as f:
                w = csv.writer(f, delimiter="\t")
                w.writerow(["scenario", "group", "photos", "stage1", "flights"])
                for group, n in GROUPS.items():
                    for i in range(n):
                        key = group + str(i + 1)
                        states[key] = dict(status="ok", blocked={})
                        w.writerow([key, group, str(p / "raw" / key), str(p / "stage" / key), "height4"])
            write_json(m / "status.json", states)
            rows = rows_for(p)
            self.assertEqual(len(COLUMNS), 29)
            self.assertEqual(len(rows), 96)
            self.assertEqual({r["status"] for r in rows}, {"not_run"})
            self.assertEqual(summarize(rows).count("Paired scenes"), 3)

    def test_stale_baseline(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            card = dict(
                method="official",
                status="ok",
                scenario="toy",
                group="tower",
                seed=0,
                resolution=2,
                iters=30000,
                stage1_md5="x",
                manifest_sha256="m",
                evaluator="e",
                official="o",
                roi_photos="p",
            )
            write_json(p / "run_card.json", card)
            self.assertEqual(len(match_baseline(p, card)), 64)
            for field in ("stage1_md5", "official", "seed", "resolution", "evaluator", "iters"):
                with self.assertRaises(ValueError):
                    match_baseline(p, {**card, field: "changed"})


if __name__ == "__main__":
    unittest.main()
