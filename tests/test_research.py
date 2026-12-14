"""Run research checks offline. Never invoke a provider or Docker in unit tests."""

from contextlib import chdir, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import research as lab

TRAIN = lab.SAMPLES / "train.json"
HOLDOUT = lab.SAMPLES / "holdout.json"
PROPOSAL = lab.SAMPLES / "proposal.txt"


def schedules(jobs):
    return [lab.allocate("longest-first", **case) for case in jobs]


class Policies(unittest.TestCase):
    def test_coverage_and_repeatability(self):
        r = Random(8)
        for size in (2, 8, 17, 96):
            for workers in (2, min(size, 16)):
                forecasts = [r.randint(1, 1000) for _ in range(size)]
                for rule in lab.RULES:
                    plan = lab.allocate(rule, forecasts, workers)
                    self.assertTrue(lab.valid_plan(plan, size, workers))
                    self.assertEqual(plan, lab.allocate(rule, forecasts, workers))

    def test_exact_witness(self):
        case = dict(workers=2, estimate_ms=[50, 60, 50, 60], actual_ms=[1, 9, 2, 8],
                    baseline=[0, 1, 0, 1])
        result = lab.score([case], [[0, 0, 1, 1]])
        self.assertEqual([17, 10], result["total_ms"])
        self.assertEqual([17, 10], result["p90_ms"])
        self.assertAlmostEqual(100 * 7 / 17, result["median_gain_pct"])
        for plans in ([], [[]], [[0, 1]], [[0, 1, 0, 1, 0]], [[0, 1, 0, 2]],
                      [[0, 0, 0, 0]], [[0, True, 0, 1]], [[0, 1, 0.0, 1]]):
            with self.assertRaises(ValueError):
                lab.score([case], plans)

    def test_replay_and_selection(self):
        with patch("factory.model") as model, patch("factory.run_check") as run:
            first = lab.search(TRAIN, HOLDOUT)
            self.assertEqual(first, lab.search(TRAIN, HOLDOUT))
            self.assertEqual("DISCUSS", first["decision"])
            self.assertEqual("refine", first["selected"])
            self.assertAlmostEqual(23.6, first["holdout"]["median_gain_pct"], places=1)
            self.assertEqual(len(lab.RULES), len(first["trials"]))
            self.assertEqual(12, len(first["assignments"]))
            run.assert_not_called()
            model.assert_not_called()

    def test_empty_shortlist_leaves_holdout_unopened(self):
        report = lab.search(TRAIN, Path("unopened.json"), target=90)
        self.assertEqual("KEEP", report["decision"])
        self.assertIsNone(report["selected"])
        self.assertNotIn("holdout", report)

    def test_no_reselection_after_holdout_failure(self):
        with TemporaryDirectory() as tmp:
            cases = lab.load_cases(HOLDOUT)
            for case in cases:
                case["baseline"] = lab.allocate("refine", **lab.forecast(case))
            saved = Path(tmp) / "final.json"
            saved.write_text(json.dumps(cases))
            with patch.object(lab, "evaluate", wraps=lab.evaluate) as run:
                report = lab.search(TRAIN, saved)
            self.assertEqual(1 + len(lab.RULES), run.call_count)
            self.assertEqual("refine", report["selected"])
            self.assertEqual("KEEP", report["decision"])

    def test_duplicate_and_contaminated_windows(self):
        with self.assertRaisesRegex(ValueError, "overlaps"):
            lab.search(TRAIN, TRAIN)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "repeated.json"
            path.write_text(json.dumps(lab.load_cases(TRAIN) * 2))
            with self.assertRaisesRegex(ValueError, "duplicate"):
                lab.load_cases(path)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            lab.parse('{"workers":2,"workers":3}')

    def test_bounds_and_guards(self):
        for case in ({"workers": True}, {"workers": 3, "estimate_ms": [1, 2]},
                     {"workers": 2, "estimate_ms": [0, 10]},
                     {"workers": 2, "estimate_ms": [1] * 97}):
            with self.assertRaises(ValueError):
                lab.forecast(case)
        result = dict(total_ms=[100, 70], p90_ms=[12, 13],
                      median_gain_pct=15, worst_gain_pct=-10.1)
        self.assertEqual(2, len(lab.failures(result, 10)))
        result.update(p90_ms=[12, 12], worst_gain_pct=-10)
        self.assertFalse(lab.failures(result, 10))


class Isolation(unittest.TestCase):
    def test_local_candidate_only_runs_in_docker_using_estimates(self):
        def runner(config, files, kind, host):
            self.assertIs(host, False)
            self.assertEqual(lab.IMAGE, config["image"])
            self.assertEqual(kind, "regression")
            self.assertEqual(PROPOSAL.read_text(), files["bench/candidate.py"])
            jobs = json.loads(files["bench/inputs.json"])
            for job in jobs:
                self.assertEqual({"estimate_ms", "workers"}, set(job))
            return 0, json.dumps(schedules(jobs))
        with patch("factory.run_check", side_effect=runner) as docker, patch("factory.model") as model:
            report = lab.search(TRAIN, HOLDOUT, candidates=[PROPOSAL])
            self.assertEqual(2, docker.call_count)
            self.assertEqual(1, len(report["proposals"]))
            model.assert_not_called()

    def test_model_budget_and_payload(self):
        with patch("factory.model") as model, patch("subprocess.run") as preflight, \
                patch.object(lab, "isolated", side_effect=lambda source, jobs: schedules(jobs)):
            model.return_value = {"source": "proposal"}
            preflight.return_value.returncode = 0
            report = lab.search(TRAIN, HOLDOUT, generate=2)
            self.assertEqual(2, report["model_calls"])
            self.assertEqual(2, model.call_count)
            for call in model.call_args_list:
                payload = call.args[2]
                self.assertEqual({"target_pct", "prior"}, set(payload))
                for prior in payload["prior"]:
                    self.assertEqual({"name", "median_gain_pct", "passes"}, set(prior))
            self.assertEqual("generated-1", model.call_args.args[2]["prior"][-1]["name"])

    def test_proposal_limit_precedes_api_calls(self):
        with patch("factory.model") as model, patch("factory.run_check") as docker:
            with self.assertRaises(ValueError):
                lab.search(TRAIN, HOLDOUT, candidates=[PROPOSAL], generate=2)
            with self.assertRaises(ValueError):
                lab.isolated("x" * (lab.MAX_SOURCE + 1), [])
            with patch("subprocess.run") as preflight:
                preflight.return_value.returncode = 1
                with self.assertRaisesRegex(ValueError, "pinned"):
                    lab.search(TRAIN, HOLDOUT, generate=1)
            model.assert_not_called()
            docker.assert_not_called()

    def test_bad_runner_cannot_fall_back_to_host(self):
        with patch("factory.run_check", return_value=(1, "failure")) as docker:
            with self.assertRaisesRegex(ValueError, "Docker"):
                lab.search(TRAIN, HOLDOUT, candidates=[PROPOSAL])
            self.assertEqual(1, docker.call_count)
            self.assertFalse(docker.call_args.kwargs["host"])
        with patch("factory.run_check", return_value=(0, '{"score":100}')):
            with self.assertRaisesRegex(ValueError, "skipped"):
                lab.search(TRAIN, HOLDOUT, candidates=[PROPOSAL])

    def test_inconsistent_proposal_fails(self):
        cases = lab.load_cases(TRAIN)
        plans = schedules(map(lab.forecast, cases))
        with patch.object(lab, "isolated", side_effect=[plans, plans]):
            with self.assertRaisesRegex(ValueError, "inconsistent"):
                lab.evaluate(cases, "custom", "example")


class Commands(unittest.TestCase):
    def test_usage_log_survives_failed_validation_and_resets_context(self):
        with TemporaryDirectory() as tmp, chdir(tmp), redirect_stdout(StringIO()):
            prior = lab.factory.USAGE.get()
            path = lab.evidence_path()
            with self.assertRaises(ValueError), lab.usage_log(path, True):
                lab.factory.USAGE.get().write(b'{"input_tokens": 37}\n')
                raise ValueError("validation unavailable")
            self.assertIs(prior, lab.factory.USAGE.get())
            log = path.with_suffix(".usage.jsonl")
            self.assertEqual(0, log.stat().st_mode & 0o077)
            self.assertEqual(37, json.loads(log.read_text())["input_tokens"])

    def test_demo_report_private_and_unique(self):
        with TemporaryDirectory() as tmp, chdir(tmp), redirect_stdout(StringIO()):
            lab.main(["demo"])
            lab.main(["demo"])
            reports = list(Path("reports").glob("research-*.json"))
            self.assertEqual(2, len(reports))
            self.assertEqual(reports[0].read_bytes(), reports[1].read_bytes())
            self.assertEqual(0, reports[0].stat().st_mode & 0o077)
            self.assertTrue(json.loads(reports[0].read_text())["demo"])

    def test_preview_only(self):
        with TemporaryDirectory() as tmp, chdir(tmp), redirect_stdout(StringIO()) as output:
            lab.main(["plan", "refine", str(lab.SAMPLES / "next.json")])
            result = json.loads(output.getvalue())
            self.assertTrue(lab.valid_plan(result["assignment"], 9, 3))
            self.assertFalse(Path("reports").exists())


if __name__ == "__main__":
    unittest.main()
