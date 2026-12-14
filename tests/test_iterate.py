"""Checks for independent trials, immutable selection and calibration behavior."""
import base64
from contextlib import redirect_stderr, redirect_stdout
import csv
import hashlib
from io import StringIO
from itertools import permutations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import iterate as it
from benchmarks import exploration, replay_exploration

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "iterations" / "ci"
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
        rule = it.protocol()
        with patch.object(it, "synthetic", side_effect=AssertionError("unexpected dataset access")):
            # Use the recorded generator for the integrity commitment only.
            with patch.object(it, "protocol", return_value=rule):
                replay = it.search(self.cases, "synthetic")
        # v2 changes how we detect re-labeled groups, but all v1 example choices are identical.
        self.assertEqual(self.lock | {"version": 2, "protocol": rule}, replay)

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

    def test_worker_relabeling_cannot_meet_an_exploration_minimum(self):
        a = [[1, 0, 1, 2], [0, 1, 1, 0]]
        b = [[2, 1, 2, 0], [1, 0, 0, 1]]
        self.assertEqual(it.grouping_digest(a), it.grouping_digest(b))
        self.assertNotEqual(it.grouping_digest(a), it.grouping_digest([b[0], [1, 0, 1, 0]]))
        times = [62, 41, 69, 66, 56, 31, 74, 42, 43]
        cases = [dict(workers=2, estimate_ms=times, actual_ms=[t + 5 + j for t in times],
                      baseline=it.ci.allocate("refine", times, 2)) for j in range(8)]
        lock = it.search(cases, "local", 6)
        seen = {it.grouping_digest([c["baseline"] for c in cases])}
        for row in lock["rounds"]:
            plans = it.schedules(it.Policy(**row["policy"]), cases)
            self.assertEqual(row["schedule_digest"], it.digest(plans))
            seen.add(it.grouping_digest(plans))
            self.assertEqual(len(seen), row["round"] + 1)
        self.assertEqual(lock["protocol"]["distinct_by"], "worker_groups")

    def test_invalid_history_metadata_is_rejected_even_with_its_own_digest(self):
        for edit in [{"mode": "unknown"}, {"version": 999}, {"version": True}, {"version": 2},
                     {"target_pct": 0}, {"baseline": {}},
                     {"protocol": self.lock["protocol"] | {"rounds": 10, "exploration": 4}}]:
            with TemporaryDirectory() as d:
                data = self.lock | edit
                it.write_json(Path(d) / "lock.json", data)
                with self.assertRaises(ValueError):
                    it.read_lock(Path(d), it.digest(data))

    def test_full_37_trial_walkthrough_keeps_the_better_later_record(self):
        lock = it.search(self.cases, "synthetic", 37)
        self.assertEqual(lock["protocol"]["exploration"], 14)
        self.assertEqual(len(lock["rounds"]), 37)
        self.assertEqual(lock["secretary_first_record"], 15)
        self.assertEqual(lock["selected_round"], 16)
        self.assertLess(lock["rounds"][0]["score"]["worst_gain_pct"], -10)
        seen = {it.grouping_digest([c["baseline"] for c in self.cases])}
        for row in lock["rounds"]:
            plans = it.schedules(it.Policy(**row["policy"]), self.cases)
            seen.add(it.grouping_digest(plans))
        self.assertEqual(len(seen), 38)
        result = it.evaluate(lock, it.synthetic(it.FINAL_SEED))
        self.assertEqual(result["primary"]["score"]["wins"], 40)
        self.assertAlmostEqual(result["primary"]["score"]["median_gain_pct"], 8.07, places=2)
        self.assertAlmostEqual(result["perfect_estimates"]["score"]["median_gain_pct"], -5.08, places=2)
        self.assertTrue(result["perfect_estimates"]["gate_failures"])

    def test_secretary_example(self):
        odds = {r: r / 40 * sum(1 / k for k in range(r, 40)) for r in range(1, 40)}
        self.assertEqual(it.EXPLORE, max(odds, key=odds.get))
        self.assertEqual(16, it.secretary(self.rows))
        self.assertEqual(18, self.lock["selected_round"])

    def test_minimum_is_a_ceiling_and_separate_from_classic_cutoff(self):
        for budget in range(2, 41):
            plan = it.exploration_plan(budget)
            minimum = plan["minimum_exploration"]
            self.assertLess((minimum - 1) * 100, 37 * budget)
            self.assertGreaterEqual(minimum * 100, 37 * budget)
            self.assertGreaterEqual(plan["remaining"], 1)
            self.assertEqual(minimum + plan["remaining"], budget)
        self.assertEqual(it.exploration_minimum(10), 4)
        self.assertEqual(it.observation_count(10), 3)
        self.assertEqual(it.exploration_minimum(40), 15)
        self.assertEqual(it.replay(self.lock, 10)["minimum_exploration"], 4)
        self.assertIsNone(it.replay(self.lock, 1)["minimum_exploration"])
        for invalid in (-1, 0, 1, True, 2.0, 41, "10", None):
            with self.assertRaises(ValueError):
                it.exploration_plan(invalid)

    def test_planning_is_free_and_does_not_inspect_inputs(self):
        with patch.object(it, "search", side_effect=AssertionError), patch.object(
                it, "window", side_effect=AssertionError), redirect_stdout(StringIO()) as out:
            it.main(["explore", "--budget", "10", "--json"])
        self.assertEqual(json.loads(out.getvalue()), {"budget": 10, "minimum_exploration": 4, "remaining": 6})
        with redirect_stdout(StringIO()) as out:
            it.main(["explore", "--budget", "40"])
        self.assertIn("15 distinct", out.getvalue())
        with TemporaryDirectory() as d, redirect_stderr(StringIO()), redirect_stdout(StringIO()):
            path = Path(d) / "never-created"
            for args in [["train", str(path), "--budget", "41"], ["demo", str(path), "--budget", "1"],
                         ["train", str(path), "--observe", "0"], ["explore", "--budget", "0"]]:
                with self.assertRaises(SystemExit):
                    it.main(args)
            self.assertFalse(path.exists())

    def test_actual_search_changes_after_the_minimum_and_cannot_stop_inside_it(self):
        lock = it.search(self.cases, "synthetic", budget=10)
        early = it.search(self.cases, "synthetic", budget=10, stop_on_record=True)
        self.assertEqual([r["phase"] for r in lock["rounds"]], ["explore"] * 4 + ["focus"] * 6)
        self.assertEqual(lock["rounds"][:4], self.rows[:4])
        self.assertNotEqual(lock["rounds"][4]["schedule_digest"], self.rows[4]["schedule_digest"])
        # Trial four already qualifies, but the first new record beyond the minimum is nine.
        self.assertEqual(4, early["rounds"][3]["incumbent"])
        self.assertEqual(9, early["selected_round"])
        self.assertEqual(lock["rounds"][:9], early["rounds"])
        self.assertEqual(9, it.replay(early)["budget"])
        with self.assertRaisesRegex(ValueError, "only 9"):
            it.replay(early, 10)
        self.assertNotEqual(it.digest(early), it.digest(lock))

    def test_if_no_later_record_search_keeps_earlier_result_within_budget(self):
        lock = it.search(self.cases, "synthetic", 12, True)
        self.assertEqual(5, lock["protocol"]["exploration"])
        self.assertEqual(12, len(lock["rounds"]))
        self.assertIsNone(lock["secretary_first_record"])
        self.assertEqual(4, lock["selected_round"])
        self.assertEqual(lock["rounds"][3]["policy"], lock["selected_policy"])

    def test_patience_is_explicit_and_cannot_be_combined_with_record_stopping(self):
        for invalid in (0, -1, False, True, 1.5, "3"):
            with self.assertRaisesRegex(ValueError, "positive integer"):
                it.exploration_plan(10, patience=invalid)
        with self.assertRaisesRegex(ValueError, "only one"):
            it.protocol(10, True, patience=2)
        with self.assertRaisesRegex(ValueError, "historical"):
            it.protocol(version=1, patience=8)
        with patch.object(it, "search", side_effect=AssertionError), redirect_stdout(StringIO()) as out:
            it.main(["explore", "--budget", "10", "--patience", "3", "--json"])
        self.assertEqual(json.loads(out.getvalue()), {
            "budget": 10, "minimum_exploration": 4, "remaining": 6, "patience": 3})
        with redirect_stdout(StringIO()) as out:
            it.main(["explore", "--budget", "10", "--patience", "6"])
        self.assertIn("no room", out.getvalue())
        with TemporaryDirectory() as tmp, redirect_stderr(StringIO()), redirect_stdout(StringIO()):
            path = Path(tmp) / "unused"
            for args in [["explore", "--budget", "10"], ["train", str(path)], ["demo", str(path)]]:
                for flags in [["--patience", "0"], ["--patience", "2", "--stop-on-record"]]:
                    with self.assertRaises(SystemExit):
                        it.main(args + flags)
            self.assertFalse(path.exists())

    def test_patience_starts_after_floor_and_resets_on_the_boundary(self):
        rule = it.protocol(10, patience=3)
        self.assertFalse(it.search_complete(rule, 6, 1))
        self.assertTrue(it.search_complete(rule, 7, 1))
        self.assertFalse(it.search_complete(rule, 7, 7))
        self.assertFalse(it.search_complete(rule, 9, 7))
        self.assertTrue(it.search_complete(rule, 10, 10))
        short = it.search(self.cases, "synthetic", 10, patience=3)
        self.assertEqual((len(short["rounds"]), short["selected_round"]), (7, 4))
        late = it.search(self.cases, "synthetic", 10, patience=5)
        self.assertEqual((len(late["rounds"]), late["selected_round"]), (10, 9))
        self.assertEqual(short["rounds"], late["rounds"][:7])
        rows, modules = replay_exploration.read_trace()
        measured = replay_exploration.cases(rows[:11], modules, "training", 10)
        empty = it.search(measured, "local", 10, patience=1)
        self.assertEqual((len(empty["rounds"]), empty["selected_round"]), (10, 0))
        self.assertEqual(empty["selected_policy"], it.ORIGINAL._asdict())

    def test_patience_survives_validation_replay_and_calibration(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            path = Path(tmp) / "hybrid"
            it.main(["demo", str(path), "--budget", "40", "--patience", "8"])
            key = read(path / "results.json")["lock_digest"]
            lock = it.read_lock(path, key)
            self.assertEqual(lock["rounds"], self.rows[:26])
            self.assertEqual(lock["selected_round"], 18)
            with redirect_stdout(StringIO()) as out:
                it.main(["replay", "--local", str(path), key, "--json"])
            self.assertEqual(json.loads(out.getvalue())["recorded"], {
                "budget": 40, "minimum_exploration": 15, "trials": 26, "selected_round": 18,
                "stop_on_record": False, "version": 2, "patience": 8})
            gate = read(path / "calibration/gate.json")
            self.assertEqual(gate["protocol"]["original"], lock["protocol"])
            self.assertEqual(it.read_gate(path / "calibration", it.digest(gate)), gate)
            for k in (None, 1, 7, 9):
                with self.assertRaises(ValueError):
                    it.check_history(lock | {"protocol": lock["protocol"] | {"patience": k}})
            for count in (25, 27, 40):
                with self.assertRaises(ValueError):
                    it.check_history(lock | {"rounds": self.rows[:count]})

    def test_stops_match_published_paired_histories(self):
        root = Path(it.__file__).resolve().parents[1]
        rules = {"hybrid": it.protocol(40, patience=8), "record": it.protocol(40, True)}
        with (root / "benchmarks/recall/pairs.csv").open(encoding="utf-8") as stream:
            histories = list(csv.DictReader(stream))
        self.assertEqual(len(histories), 1000)
        for row in histories:
            records = set(row["training_records"].split("|"))
            for label, rule in rules.items():
                leader = 0
                for step in range(1, 41):
                    if str(step) in records:
                        leader = step
                    if it.search_complete(rule, step, leader):
                        break
                self.assertEqual((step, leader), (int(row[label + "_trials"]), int(row[label + "_round"])),
                                 (label, row["train_seed"]))
        # A one-ulp difference in the weighted sum changes this search on Python 3.12+.
        lock = it.search(it.synthetic(91500011), "synthetic", 40, patience=8)
        self.assertEqual((len(lock["rounds"]), lock["selected_round"]), (23, 1))

    def test_report_names_the_baseline_and_handles_a_single_improvement(self):
        with TemporaryDirectory() as tmp:
            trial = Path(tmp) / "short"
            with redirect_stdout(StringIO()) as first:
                it.train(trial, None, budget=2)
            self.assertIn("1 improvement • locked round 2", first.getvalue())
            rows, modules = replay_exploration.read_trace()
            cases = replay_exploration.cases(rows[:11], modules, "training", 10)
            data = Path(tmp) / "observed.json"
            data.write_text(json.dumps(cases), encoding="utf-8")
            run = Path(tmp) / "measured"
            with redirect_stdout(StringIO()) as message:
                key = it.train(run, data, budget=10, stop_on_record=True)
                it.show_replay(it.replay(it.read_lock(run, key)))
            self.assertIn("no option qualified", message.getvalue())
            self.assertIn("kept the current schedule", message.getvalue())
            self.assertNotIn("round 0", message.getvalue())

    def test_measured_trace_keeps_reference_across_both_evaluations(self):
        result = replay_exploration.replay()
        self.assertEqual(result, {
            "serial_runs": 54, "modeled_builds": 50, "minimum": 4, "alternatives": 10,
            "best_training_median_pct": 0.262, "selected_policy": it.ORIGINAL._asdict(),
            "first_evaluation": "KEEP_BASELINE", "final_evaluation": "RETAINED_BASELINE",
        })

    def test_early_stop_preserves_evaluation_and_calibration_constraints(self):
        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            path = Path(d) / "trial"
            it.main(["demo", str(path), "--budget", "40", "--stop-on-record"])
            lock = read(path / "lock.json")
            self.assertTrue(lock["protocol"]["stop_on_record"])
            self.assertEqual(16, lock["selected_round"])
            self.assertEqual(self.rows[:16], lock["rounds"])
            replay = it.replay(lock)
            self.assertEqual(replay["recorded"], {"version": 2, "budget": 40,
                             "minimum_exploration": 15, "trials": 16, "selected_round": 16, "stop_on_record": True})
            self.assertEqual(replay["budget"], 16)
            with redirect_stdout(StringIO()) as out:
                it.show_replay(replay)
            self.assertIn("budget 40, exploration 15, completed 16, kept round 16", out.getvalue())
            self.assertEqual(it.digest(lock), read(path / "results.json")["lock_digest"])
            gate = read(path / "calibration" / "gate.json")
            self.assertEqual(gate["protocol"]["original"], lock["protocol"])
            self.assertEqual(gate["fitted"], lock["selected_policy"])
            with self.assertRaisesRegex(ValueError, "already exist"):
                it.validate(path, it.digest(lock), None)

    def test_insufficient_distinct_work_and_rewritten_stops_are_invalid(self):
        rows = self.rows
        for change in [
            {"rounds": rows[:15]},
            {"rounds": rows[:16]},
            {"rounds": [rows[0] | {"phase": "focus"}] + rows[1:]},
            {"rounds": [rows[0] | {"schedule_digest": rows[1]["schedule_digest"]}] + rows[1:]},
            {"protocol": self.lock["protocol"] | {"stop_on_record": True}},
            {"protocol": self.lock["protocol"] | {"exploration": 0}},
            {"secretary_first_record": 4}, {"selected_round": 16}, {"selected_policy": self.lock["baseline"]},
        ]:
            with self.assertRaises(ValueError):
                it.check_history(self.lock | change)
        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            path = Path(d) / "empty"
            with patch.object(it, "schedules", lambda policy, cases: [c["baseline"] for c in cases]):
                with self.assertRaisesRegex(ValueError, "inconclusive"):
                    it.train(path, None, 10, True)
            self.assertFalse(path.exists())

    def test_exploration_benchmark_and_fresh_window(self):
        path = Path(it.__file__).resolve().parents[1] / "benchmarks/exploration.csv"
        with path.open(encoding="utf8", newline="") as stream:
            rows = [{key: (float(v) if key.endswith("pct") else int(v)) for key, v in raw.items()}
                    for raw in csv.DictReader(stream)]
        self.assertEqual(exploration.summary(rows), {
            "pairs": 40, "median_trials_saved": 19, "same_policy": 20,
            "early_passes": 39, "full_passes": 39, "both_pass": 38,
            "early_higher_median": 10, "full_higher_median": 10,
        })
        self.assertEqual(80, len({r[key] for r in rows for key in ("train_seed", "eval_seed")}))
        used = set()
        first = exploration.compare(71480100, 71490100, used)
        self.assertEqual(first, rows[0])
        self.assertEqual(len(used), 80)
        with self.assertRaisesRegex(ValueError, "overlap"):
            exploration.compare(71490100, 71480100, used)

    def test_exact_cutoff_against_random_orders_by_exhaustion(self):
        # The classical problem uses distinct ranks and an irrevocable choice.
        for n in range(1, 8):
            wins = [0] * n
            for order in permutations(range(n)):
                for r in range(n):
                    threshold = max(order[:r], default=-1)
                    first = next((v for v in order[r:] if v > threshold), None)
                    wins[r] += first == n - 1
            self.assertEqual(it.observation_count(n), max(range(n), key=lambda r: (wins[r], r)))

    def test_every_replay_budget_and_observation_matches_the_saved_improvements(self):
        self.assertEqual(LOCK, it.EXAMPLE_LOCK)
        with patch.object(it, "evaluate", side_effect=AssertionError), patch.object(
                it, "search", side_effect=AssertionError):
            for budget in range(1, 41):
                kept = [i for i in (4, 15, 16, 18) if i <= budget]
                for k in range(budget):
                    result = it.replay(self.lock, budget, k)
                    expected = next((i for i in kept if i > k), None)
                    self.assertEqual(result["first_record"], expected)
                    self.assertEqual(result["unused"], 0 if not expected else budget - expected)
                    self.assertEqual(result["improvements"], kept)
                    self.assertEqual(result["best_round"], kept[-1] if kept else None)
        self.assertEqual(it.digest(self.lock), LOCK)

    def test_read_only_replay_command_for_example_and_local_training(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "lock.json"
            path.write_bytes((EXAMPLE / "lock.json").read_bytes())
            before = path.read_bytes()
            for extra in [[], ["--local", tmp, LOCK]]:
                with redirect_stdout(StringIO()) as captured:
                    it.main(["replay", "--json", *extra])
                self.assertEqual(json.loads(captured.getvalue()), it.replay(self.lock))
            self.assertEqual(list(path.parent.iterdir()), [path])
            self.assertEqual(path.read_bytes(), before)
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                it.main(["replay", "--local", tmp, "wrong"])
        with redirect_stdout(StringIO()) as text:
            it.main(["replay", "--budget", "10"])
        self.assertIn("Observe 3 of 10", text.getvalue())
        self.assertEqual(text.getvalue().count("round 4"), 2)

    def test_replay_rejects_invalid_budgets_and_inconsistent_training(self):
        for n, k in [(0, 0), (41, 10), (40, 40), (2, -1), (True, 0), (4, False)]:
            with self.assertRaises(ValueError):
                it.replay(self.lock, n, k)
        for rows in [self.rows[1:], self.rows[::-1], [self.rows[0] | {"incumbent": 1}] + self.rows[1:]]:
            with self.assertRaises(ValueError):
                it.replay(self.lock | {"rounds": rows})

    def test_browser_replay_uses_the_same_trial_history(self):
        page = (EXAMPLE.parent / "report.html").read_text()
        rows, _ = json.JSONDecoder().raw_decode(page.split("const rows=", 1)[1])
        self.assertEqual(rows, self.rows)
        script = page.split("<script>")[1].split("</script>")[0]
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + digest + "'", page)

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
