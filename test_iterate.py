"""Checks for independent trials, immutable selection and calibration behavior."""
from contextlib import redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import iterate as it

EXAMPLE = Path(__file__).resolve().parent / "examples" / "iterations" / "ci"
LOCK = "6e92802863c9ae0f8bc45cf32923f4841021e73a43026e0e08663ac940c0408d"
GATE = "4c2445d29a01bb93c1d68d353028eae9b4b2058c0d2e1c93e59bacccc0dc4795"


def read(path):
    return json.loads(path.read_bytes())


class Trials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = it.read_lock(EXAMPLE, LOCK)
        cls.rows = cls.lock["rounds"]
        cls.cases = it.synthetic(it.TRAIN_SEED)

    def test_one_record_per_distinct_policy_and_assignment(self):
        self.assertEqual(list(range(1, 41)), [r["round"] for r in self.rows])
        self.assertEqual(40, len({it.Policy(**r["policy"]) for r in self.rows}))
        self.assertEqual(40, len({r["schedule_digest"] for r in self.rows}))
        with (EXAMPLE / "rounds.csv").open(encoding="utf8") as handle:
            ledger = list(csv.DictReader(handle))
        self.assertEqual([r["critique"] for r in self.rows], [r["critique"] for r in ledger])
        self.assertTrue(all(r["nearest_prior"] < r["round"] for r in self.rows))

    def test_every_score_and_gate_replays(self):
        best = self.lock["baseline"]
        leader = it.ci.score(self.cases, it.schedules(it.Policy(**best), self.cases))
        for row in self.rows:
            plans = it.schedules(it.Policy(**row["policy"]), self.cases)
            self.assertEqual(row["schedule_digest"], it.digest(plans))
            stats = it.ci.score(self.cases, plans)
            self.assertEqual(row["score"], stats)
            reasons = it.ci.failures(stats, it.TARGET)
            self.assertEqual(it.critique(stats, leader, reasons), (row["action"], row["critique"]))
            if row["action"] == "KEEP":
                self.assertFalse(reasons)
                self.assertGreater(it.rank(stats), it.rank(leader))
                leader = stats
        self.assertEqual([4, 15, 16, 18], [r["round"] for r in self.rows if r["action"] == "KEEP"])

    def test_selection_has_no_access_to_holdout(self):
        with patch.object(it, "synthetic", side_effect=AssertionError("unexpected dataset access")):
            # Use the recorded generator for the integrity commitment only.
            with patch.object(it, "protocol", return_value=self.lock["protocol"]):
                replay = it.search(self.cases, "synthetic")
        self.assertEqual(self.lock, replay)

    def test_feedback_changes_the_next_ranking(self):
        p = it.Policy(800, 0, "refine")
        q = it.Policy(4000, 0, "refine")
        template = self.rows[17]["score"]
        good = template | {"median_gain_pct": 20}
        poor = template | {"worst_gain_pct": -80}
        order = [(p, good), (q, poor)]
        def priority(candidate):
            return it.acquisition(candidate, order, 4000, 17)[0]
        self.assertGreater(priority(p), priority(q))
        order[:] = [(p, poor), (q, good)]
        self.assertGreater(priority(q), priority(p))

    def test_no_padding_for_uninformative_data(self):
        case = {"workers": 2, "estimate_ms": [1, 1], "actual_ms": [1, 1], "baseline": [0, 1]}
        with self.assertRaisesRegex(ValueError, "too few distinct"):
            it.search([case] * 8, "local")

    def test_secretary_example(self):
        odds = {r: r / 40 * sum(1 / k for k in range(r, 40)) for r in range(1, 40)}
        self.assertEqual(it.EXPLORE, max(odds, key=odds.get))
        self.assertEqual(16, it.secretary(self.rows))
        self.assertEqual(18, self.lock["selected_round"])

    def test_validation_does_not_train(self):
        result = read(EXAMPLE / "results.json")
        with patch.object(it, "search", side_effect=AssertionError("tried to retune")):
            replay = it.evaluate(self.lock, it.synthetic(it.FINAL_SEED))
        self.assertEqual(result, replay)
        self.assertEqual("DISCUSS_SHADOW_TEST", replay["decision"])
        self.assertEqual(40, replay["omit_one"]["pass_count"])
        self.assertLess(replay["perfect_estimates"]["score"]["median_gain_pct"], 0)
        self.assertLess(replay["extra_jitter"]["score"]["worst_gain_pct"], -10)

    def test_no_contamination_or_mutable_selection(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            it.evaluate(self.lock, self.cases)
        with self.assertRaisesRegex(ValueError, "commitment mismatch"):
            it.read_lock(EXAMPLE, "changed")
        with self.assertRaisesRegex(ValueError, "already exist"):
            it.validate(EXAMPLE, LOCK, None)
        with patch.object(it, "TARGET", 1), self.assertRaisesRegex(ValueError, "protocol changed"):
            it.read_lock(EXAMPLE, LOCK)


class Calibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = EXAMPLE / "calibration"
        cls.record = it.read_gate(cls.folder, GATE)
        cls.final = read(cls.folder / "gate-results.json")
        cls.policy = it.Policy(**cls.record["fitted"])

    def test_fresh_windows_and_precommitted_results(self):
        self.assertEqual(GATE, self.final["commitment"])
        used = set(self.record["used"])
        self.assertEqual(240, len(used))
        for name, (first, seed, second, next_seed) in it.REGIMES.items():
            past = it.regime(first, seed)
            self.assertEqual(self.record["decisions"][name], it.gate(self.policy, past))
            future = it.regime(second, next_seed)
            it.reserve(used, future)
            self.assertEqual(self.final["results"][name], it.gated_result(self.record, name, future))
        self.assertEqual(400, len(used))

    def test_known_benefits_and_failure(self):
        results = self.final["results"]
        for name in ("accurate", "noisy"):
            self.assertEqual("RETAINED_BASELINE", results[name]["decision"])
            self.assertEqual(0, results[name]["gated"]["score"]["median_gain_pct"])
            self.assertLess(results[name]["always_fitted"]["score"]["worst_gain_pct"], -10)
        self.assertEqual("DISCUSS_SHADOW_TEST", results["setup"]["decision"])
        self.assertEqual("REJECT", results["abrupt"]["decision"])
        self.assertLess(results["abrupt"]["gated"]["score"]["median_gain_pct"], 0)

    def test_thin_or_drifting_calibration_uses_original(self):
        shift = [{"actual_ms": [3000 + 2500 * (i >= 10)] * 3, "estimate_ms": [100] * 3}
                 for i in range(20)]
        for samples in (shift, shift[:10]):
            outcome = it.gate(self.policy, samples)
            self.assertTrue(outcome["reasons"])
            self.assertEqual(it.ORIGINAL._asdict(), outcome["selected_policy"])

    def test_rejects_reuse_and_gate_tampering(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            it.reserve(set(self.record["used"]), it.synthetic(it.TRAIN_SEED))
        with self.assertRaisesRegex(ValueError, "commitment mismatch"):
            it.read_gate(self.folder, LOCK)
        with self.assertRaisesRegex(ValueError, "already recorded"):
            it.validate_gate(self.folder, GATE)

    def test_preview_falls_back_after_unsupported_change_or_rejection(self):
        job = read(it.ci.SAMPLES / "next.json")
        for name, context in [("setup", "changed"), ("setup", "unknown"), ("abrupt", "unchanged")]:
            result = it.preview(self.folder, GATE, name, job, context)
            self.assertEqual(it.ORIGINAL._asdict(), result["policy"])
        self.assertEqual(self.policy._asdict(),
                         it.preview(self.folder, GATE, "setup", job, "unchanged")["policy"])

    def test_local_mode_uses_distinct_windows_and_private_evidence(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            root = Path(tmp) / "evidence"
            inputs = []
            for seed in (701, 702, 703, 704):
                path = Path(tmp) / f"{seed}.json"
                path.write_bytes(it.encode(it.synthetic(seed)))
                inputs.append(path)
            original = it.train(root, inputs[0])
            with self.assertRaisesRegex(ValueError, "mode"):
                it.validate(root, original, None)
            it.validate(root, original, inputs[1])
            output = root / "stage2"
            with self.assertRaisesRegex(ValueError, "overlap"):
                it.calibrate(root, original, output, inputs[0], inputs[1])
            commitment = it.calibrate(root, original, output, inputs[2], inputs[1])
            with self.assertRaisesRegex(ValueError, "overlap"):
                it.validate_gate(output, commitment, inputs[2])
            results = it.validate_gate(output, commitment, inputs[3])
            self.assertEqual(["local"], list(results))
            self.assertEqual(0, output.stat().st_mode & 0o077)


if __name__ == "__main__":
    unittest.main()
