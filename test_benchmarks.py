"""Test scheduling, rejection, nearest-rank timing gates and sensitivity to outliers."""
from contextlib import redirect_stdout, redirect_stderr
import csv
from io import StringIO
from pathlib import Path
import tempfile
import unittest

from benchmarks import checks, summarize


class Measurement(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "t.csv"
        self.rows = [[str(i), case, str(jobs[0]), "verified" if case in ("valid", "with-design")
                      else "rejected", "100", "85"] for i, (case, jobs) in enumerate(checks.order(10), 1)]

    def render(self):
        with self.path.open("w", newline="", encoding="utf8") as stream:
            csv.writer(stream).writerows([checks.FIELDS] + self.rows)
        return self.path

    def test_published_file_and_balanced_order(self):
        report = summarize.summarize(checks.ROOT / "benchmarks/local-checks.csv")
        self.assertTrue(report["meets_timing_criteria"])
        self.assertEqual(32, report["pooled"]["faster"])
        self.assertAlmostEqual(.25498729, float(report["pooled"]["median_reduction"]), 7)
        self.assertEqual((14978, 10209), tuple(report["pooled"][jobs]["p95_ms"] for jobs in ("one", "two")))
        for i in range(0, 40, 4):
            self.assertCountEqual(checks.SCENARIOS, [row[1] for row in self.rows[i:i + 4]])
        for name in checks.SCENARIOS:
            self.assertCountEqual(["1", "2"] * 5, [r[2] for r in self.rows if r[1] == name])

    def test_repeated_measurement_with_stronger_acceptance(self):
        report = summarize.summarize(checks.ROOT / "benchmarks/local-checks-repeat.csv")
        self.assertTrue(report["meets_timing_criteria"])
        self.assertEqual(30, report["pooled"]["faster"])
        self.assertAlmostEqual(.23934549, float(report["pooled"]["median_reduction"]), 7)
        self.assertEqual((15953, 10864), tuple(report["pooled"][jobs]["p95_ms"] for jobs in ("one", "two")))
        self.assertEqual(10, report["by_case"]["with-design"]["faster"])

    def test_exact_thresholds_and_nearest_rank(self):
        for i, time in enumerate(("160", "160", "110")):
            self.rows[i][-1] = time
        summary = summarize.summarize(self.render())
        self.assertEqual(summary["pooled"]["two"]["p95_ms"], 110)
        self.assertTrue(summary["meets_timing_criteria"])
        self.rows[2][-1] = "111"
        self.assertFalse(summarize.summarize(self.render())["criteria"]["pooled_tail"])
        with redirect_stdout(StringIO()):
            self.assertEqual(1, summarize.main([str(self.path)]))

    def test_cannot_hide_one_scenario_or_pass_on_overall_median_time(self):
        for row in self.rows:
            if row[1] == "with-design":
                row[-1] = "100"
        result = summarize.summarize(self.render())
        self.assertFalse(result["criteria"]["both_good_cases"])
        self.assertTrue(result["criteria"]["paired_median"])
        self.assertFalse(result["meets_timing_criteria"])
        for row in self.rows:
            row[-1] = "86"
        self.assertFalse(summarize.summarize(self.render())["criteria"]["paired_median"])

    def test_reject_partial_or_modified_rows(self):
        for field, bad in ((0, "2"), (1, "extra"), (2, "3"), (3, "skip"), (4, "-1"), (5, "0"), (5, "NaN")):
            good = self.rows[0][field]
            self.rows[0][field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                summarize.summarize(self.render())
            self.rows[0][field] = good
        self.rows.pop()
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as caught:
            summarize.main([str(self.render())])
        self.assertEqual(2, caught.exception.code)


class ContextProbe(unittest.TestCase):
    def test_declared_human_impact_and_routing_examples(self):
        from benchmarks import routing
        report = routing.run()
        self.assertTrue(report["synthetic"])
        self.assertEqual(70, report["contexts"])
        self.assertEqual({"peer": {"PEER_REVIEW": 29}, "unknown": {"PEER_REVIEW": 12}},
                         report["human_declaration"])
        for view, results in report["views"].items():
            with self.subTest(view=view):
                self.assertEqual({"PEER_REVIEW": 29}, results["peer"])
                self.assertEqual(27, results["routine"]["AUTHOR_ELIGIBLE"])
                self.assertEqual(2, results["routine"]["PEER_REVIEW"])
                self.assertEqual(12, sum(results["unknown"].values()))

    def test_reject_changed_diagnostics(self):
        from benchmarks import routing
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "cases.tsv"
            raw.write_text("another challenge", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "Changed"):
                routing.contexts(raw)
