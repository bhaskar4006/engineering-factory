"""A shorter run must still execute every discovered case once."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import threading
import unittest
from unittest.mock import patch

from benchmarks import verify_timing as timing
from tests import suite_worker as worker
import verify


def evidence():
    inventory = [["a", "a.first"], ["a", "a.second"], ["b", "b.only"]]
    return [{"inventory": deepcopy(inventory), "ran": group} for group in
            (["a.first", "a.second"], ["b.only"])]


class Assignment(unittest.TestCase):
    def test_unknown_modules_stay_whole_and_assignment_is_deterministic(self):
        rows = [["c", "3"], ["b", "2"], ["a", "1"], ["d", "0"], ["a", "5"]]
        with patch("tests.suite_worker.CALIBRATION") as calibration:
            calibration.read_text.return_value = '{"a":3,"b":500,"c":80}'
            # Ranked b, d (fallback 250ms), c, a. Alternate the worker order each row.
            expected = {"a": 0, "b": 0, "c": 1, "d": 1}
            self.assertEqual(worker.assignment(rows), expected)
            self.assertEqual(worker.assignment(rows[::-1]), expected)
            packaged = [["tests." + name, case] for name, case in rows]
            self.assertEqual(worker.assignment(packaged), {"tests." + k: v for k, v in expected.items()})
            for bad in ("[]", "{}", '{"a":false}', '{"a":-1}'):
                calibration.read_text.return_value = bad
                with self.assertRaises(ValueError):
                    worker.assignment(rows)

    def test_unknown_suites_and_incomplete_plans_are_refused(self):
        class Custom(unittest.TestSuite):
            pass
        with self.assertRaises(ValueError):
            list(worker.flatten(Custom()))
        for invalid in ([], [["test", "a"]], [["a", "1"], ["b", "1"]], [None, []]):
            with self.assertRaises(ValueError):
                worker.assignment(invalid)
        for invalid in ([0, 0], [0, 2], [1], [False, True]):
            with patch("tools.research.allocate", return_value=invalid), self.assertRaises(ValueError):
                worker.confirm(evidence())

    def test_reject_swaps_omissions_duplicates_and_coverage_disagreement(self):
        self.assertEqual(worker.confirm(evidence()), 3)
        for left, right in [(["a.first"], ["b.only"]), (["a.first", "a.first"], ["b.only"]),
                            (["a.first", "b.only"], ["a.second"]), ([], ["a.first", "a.second", "b.only"]),
                            (["a.first", "a.second"], ["b.only", "extra"])]:
            x, y = evidence()
            x["ran"], y["ran"] = left, right
            with self.assertRaises(ValueError):
                worker.confirm([x, y])
        for reports in (evidence()[:1], evidence() + [{}], [False, []], [{}, {}]):
            with self.assertRaises(ValueError):
                worker.confirm(reports)
        reports = evidence()
        reports[1]["inventory"].pop()
        with self.assertRaises(ValueError):
            worker.confirm(reports)

    def test_not_a_green_run_if_skipped_failed_or_expected_failure(self):
        def fail(case):
            case.fail("deliberate")

        def skip(case):
            case.skipTest("deliberate")

        def expected(case):
            case.fail("deliberate expected failure")

        def dummy(module, action):
            return type("Demo", (unittest.TestCase,), {"__module__": module, "runTest": action})()

        for problem in (fail, skip, unittest.expectedFailure(expected)):
            suite = unittest.TestSuite([dummy("a", problem), dummy("b", lambda s: None)])
            with patch("unittest.TestLoader.discover", return_value=suite), redirect_stderr(StringIO()), \
                 self.assertRaises(ValueError):
                worker.run(0)

    def test_starting_a_case_is_insufficient_without_a_successful_completion(self):
        class Silent(unittest.TestCase):
            __module__ = "a"

            def run(self, result):
                result.startTest(self)
                result.stopTest(self)

        other = type("Other", (unittest.TestCase,), {"__module__": "b", "runTest": lambda self: None})
        suite = unittest.TestSuite([Silent(), other()])
        with patch("unittest.TestLoader.discover", return_value=suite), redirect_stderr(StringIO()), \
             self.assertRaises(ValueError):
            worker.run(0)

    def test_two_distinct_environments_and_disjoint_assignments(self):
        barrier = threading.Barrier(2, timeout=10)
        homes = set()
        def fake(command, env, timeout):
            self.assertEqual(command[1:3], ["-I", "-B"])
            self.assertEqual(env["TMPDIR"], env["HOME"])
            self.assertNotIn("GH_TOKEN", env)
            self.assertTrue(Path(env["HOME"]).is_dir())
            homes.add(env["HOME"])
            barrier.wait()
            return "Ran a group\nOK\n" + json.dumps(evidence()[int(command[-1])]) + "\n"
        with patch("verify.run", side_effect=fake):
            self.assertIn("3 tests on two workers", verify.tests(2))
        self.assertEqual(len(homes), 2)
        self.assertTrue(all(not Path(home).exists() for home in homes))

    def test_malformed_worker_output_and_failure_are_not_ignored(self):
        for result in ["", "OK", '{"ran":[]}']:
            buf = StringIO()
            with patch("verify.run", return_value=result), redirect_stdout(buf):
                self.assertEqual(verify.main(["--jobs", "2", "--json"]), 1)
            self.assertEqual(json.loads(buf.getvalue())["checks"][0]["status"], "FAIL")

    def test_serial_stays_the_default_and_invalid_jobs_stop(self):
        with patch("verify.tests", return_value="ok") as selected, redirect_stdout(StringIO()):
            self.assertEqual(verify.main([]), 0)
            selected.assert_called_once_with(1)
        for value in ("0", "3", "-1"):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                verify.main(["--jobs", value])


class RecordedVerification(unittest.TestCase):
    def test_recorded_commands_on_both_interpreters_agree(self):
        result = timing.summary()
        self.assertTrue(result["offer_two_workers"])
        for key, pairs, gain in (("py312", 40, 40.6), ("py313", 12, 39.2)):
            observed = result[key]
            self.assertEqual((observed["n"], observed["tests"], observed["faster"]), (pairs, 458, pairs))
            self.assertEqual(round(observed["median_gain"], 1), gain)
            self.assertLess(observed["p95"][1], observed["p95"][0])
            self.assertGreater(observed["cpu_ratio"], 1)

    def test_same_forecast_and_measured_decision(self):
        records = timing.load("profiles")
        self.assertEqual(records[0]["by_module"], json.loads(worker.CALIBRATION.read_text(encoding="utf8")))
        choice = timing.profiles(records)
        self.assertEqual(choice["selected"], "snake")
        self.assertAlmostEqual(choice["holdout"]["median_gain_pct"], 29.255426, places=5)
        result = timing.prospective(timing.load("workers"), choice, records[0])
        self.assertEqual(result["preferred"], "snake")
        counts = result["comparisons"]["selected_vs_serial"]
        self.assertEqual((counts["n"], counts["faster"]), (42, 42))
        self.assertAlmostEqual(counts["median_gain"], 43.093125, places=5)
        self.assertAlmostEqual(counts["cpu_ratio"], 1.104611, places=5)

    def test_final_eligibility_requires_both_cli_confirmations_and_consistent_sources(self):
        pin = dict(pairs=4, python="3.12.14", tree="a" * 64, discovered="b" * 64, tests=450)
        records = [dict(order=order, block=i, mode=mode, wall_ms=100 if mode=="S" else 80,
                        cpu_ms=100, tests=450, tree=pin["tree"], discovered=pin["discovered"],
                        exit=0, suite="PASS", python=pin["python"])
                   for i, order in enumerate(timing.orders(4), 1) for mode in order]
        result = timing.confirmation(records, pin)
        self.assertTrue(result["passed"])
        self.assertFalse(timing.eligible("snake", result, {"passed": False}))
        self.assertTrue(timing.eligible("snake", result, result))
        for key, value in [("suite", "FAIL"), ("exit", 1), ("tree", "wrong"), ("discovered", "other"),
                           ("python", "3.13.5"), ("tests", 451)]:
            edited = deepcopy(records)
            edited[3][key] = value
            with self.assertRaises(ValueError):
                timing.confirmation(edited, pin)

    def test_missing_data_worse_tail_and_cpu_limit(self):
        records = timing.load("workers")
        with self.assertRaises(ValueError):
            timing.check(records[:-1], 432)
        two = [{"block": 1, "mode": key, "wall_ms": time, "cpu_ms": cpu}
               for key, time, cpu in (("S", 200, 200), ("P", 120, 230))]
        self.assertTrue(timing.compare(two, "P")["passed"])
        two[-1]["cpu_ms"] = 275
        self.assertFalse(timing.compare(two, "P")["passed"])
        two[-1]["cpu_ms"] = 230
        copies = [dict(row, block=i) for i in range(12) for row in two]
        copies[-1]["wall_ms"] = 220
        self.assertFalse(timing.compare(copies, "P")["passed"])


if __name__ == "__main__":
    unittest.main()
