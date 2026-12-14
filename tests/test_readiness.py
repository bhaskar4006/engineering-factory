import csv
from decimal import localcontext
from pathlib import Path
import tempfile
import unittest
from tools import readiness


class Readiness(unittest.TestCase):
    def evaluate(self, n, *, assigned=True, budget_usd=None, every=None, **kw):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "trials.csv"
            with path.open("w") as file:
                w = csv.DictWriter(file, fieldnames=readiness.HEADER)
                w.writeheader()
                for i in range(n):
                    row = dict(zip(readiness.HEADER, ["one","rev",str(i),100,60,10,10,2,"accepted",0,0,1]))
                    row.update(every or {})
                    if i == n - 1:
                        row.update(kw)
                    w.writerow(row)
            if assigned is False:
                return readiness.analyze(path, budget_usd=budget_usd)
            ids = path.with_suffix(".txt")
            if assigned is True:
                assigned = [str(i) for i in range(n)]
            ids.write_text("\n".join(assigned), encoding="utf8")
            return readiness.analyze(path, assigned=ids, budget_usd=budget_usd)

    def test_decimal_boundaries_do_not_invent_an_overrun(self):
        every = dict(baseline_review_minutes="10.2", assisted_review_minutes="11.22",
                     assisted_minutes="80", cost_usd="0.10")
        with localcontext() as context:
            context.prec = 6
            report = self.evaluate(60, every=every, budget_usd="6")
            self.assertEqual(report["decision"], "DISCUSS")
            self.assertEqual(report["budget"], dict(status="AT_LIMIT", limit_usd="6",
                             recorded_usd="6.00", over_by_usd=None))
            self.assertEqual(report["incremental_usd"], 6)
            for change, expect in [(dict(assisted_review_minutes="11.220000001"), "STOP"),
                                   (dict(assisted_minutes="80.000000001"), "HOLD"),
                                   (dict(assisted_minutes="79.999999999"), "DISCUSS")]:
                self.assertEqual(self.evaluate(60, every=every, **change)["decision"], expect)

    def test_budget_overrun_overrides_a_rescue_or_missing_records(self):
        for extra in [dict(), dict(outcome="rescued"), dict(assigned=False),
                      dict(assigned=["0"]), dict(outcome="abandoned"), dict(mature=0)]:
            result = self.evaluate(60, budget_usd="119.999999999999999999", **extra)
            self.assertEqual(result["decision"], "STOP")
            self.assertEqual(result["budget"]["status"], "OVER")
            self.assertEqual(result["budget"]["over_by_usd"], "0.000000000000000001")
            self.assertIn("budget", " ".join(result["reasons"]))
        self.assertEqual(self.evaluate(60, budget_usd="121")["budget"]["status"], "BELOW")
        self.assertIsNone(self.evaluate(60)["budget"])

    def test_no_spending_claim_from_partial_coverage(self):
        for extra in [dict(assigned=False), dict(assigned=["0"]), dict(mature=0)]:
            r = self.evaluate(60, budget_usd="200", **extra)
            self.assertEqual(r["budget"]["status"], "UNCONFIRMED")
            self.assertEqual(r["decision"], "HOLD")
        self.assertEqual(self.evaluate(60, budget_usd=0, every=dict(cost_usd=0))["decision"], "DISCUSS")
        self.assertEqual(self.evaluate(60, budget_usd=0)["decision"], "STOP")

    def test_invalid_decimals_fail_before_reporting_a_total(self):
        for bad in ["nan", "-1", "inf", "0.0000000000000000001", "1e-99999",
                    "1e999999", "2_0", "", " ", "2" * 75]:
            for column in ["budget_usd", "cost_usd", "assisted_review_minutes"]:
                with self.subTest(bad=bad, column=column), self.assertRaises(ValueError):
                    self.evaluate(2, **{column: bad})

    def test_evidence_floor(self):
        self.assertEqual(self.evaluate(58)["decision"], "HOLD")
        self.assertEqual(self.evaluate(59)["decision"], "DISCUSS")
        self.assertAlmostEqual(self.evaluate(30)["zero_event_upper_95"], .09503, places=4)
        self.assertEqual(self.evaluate(60, outcome="rescued")["decision"], "HOLD")
        self.assertIsNone(self.evaluate(60, mature=0)["zero_event_upper_95"])

    def test_stop(self):
        for args in (dict(escape=1),dict(unsafe=1),dict(assisted_review_minutes=30)):
            self.assertEqual(self.evaluate(4, **args)["decision"], "STOP")

    def test_legacy_csv_reports_observed_effort_without_promoting(self):
        result = self.evaluate(60, assigned=False)
        self.assertEqual(result["decision"], "HOLD")
        self.assertIsNone(result["assigned_pairs"])
        self.assertIsNone(result["zero_event_upper_95"])
        self.assertIn("--assigned", " ".join(result["reasons"]))
        self.assertEqual(result["effort_hours_released"], 40)

    def test_missing_assignments_and_relabelled_replays(self):
        ids = [str(i) for i in range(60)]
        for roster, missing, unexpected in [(ids+["60"],1,0), (ids[:10],0,50), (ids[:-1]+["other"],1,1)]:
            result = self.evaluate(60, assigned=roster)
            self.assertEqual(result["decision"], "HOLD")
            self.assertEqual(result["pairs"], 60)
            self.assertEqual(result["assigned_pairs"], len(roster))
            self.assertEqual(result["missing_pairs"], missing)
            self.assertEqual(result["unexpected_pairs"], unexpected)
            self.assertIsNone(result["zero_event_upper_95"])
            self.assertIsNone(result["effort_hours_released"])
        for roster in [[], ["0","0"], ["0"," 1"], ["0","","2"]]:
            with self.assertRaisesRegex(ValueError, "unique original pair ID"):
                self.evaluate(2, assigned=roster)

    def test_incomplete_outcomes_do_not_earn_savings(self):
        for overrides in (dict(mature=0), dict(outcome="abandoned"),
                          dict(outcome="abandoned", mature=0)):
            result = self.evaluate(60, baseline_minutes=240, assisted_minutes=15, **overrides)
            self.assertEqual(result["decision"], "HOLD")
            self.assertEqual(result["abandoned"], int("outcome" in overrides))
            self.assertEqual(result["immature"], int("mature" in overrides))
            self.assertEqual(result["baseline_minutes"], 6140)
            self.assertEqual(result["assisted_minutes"], 3555)
            self.assertEqual(result["baseline_review_minutes"], 600)
            self.assertEqual(result["assisted_review_minutes"], 600)
            self.assertEqual(result["incremental_usd"], 120)
            for key in ("effort_hours_released", "median_paired_reduction", "total_effort_ratio",
                        "total_effort_reduction", "zero_event_upper_95"):
                self.assertIsNone(result[key])

    def test_recovery_counts_work_and_safety_precedes_incomplete_data(self):
        result = self.evaluate(60, outcome="rescued", assisted_minutes=180)
        self.assertEqual(result["rescued"], 1)
        self.assertEqual(result["accepted_without_rescue"], 59)
        self.assertEqual(result["effort_hours_released"], 38)
        self.assertIsNone(result["zero_event_upper_95"])
        stopped = self.evaluate(60, assigned=["0"], outcome="abandoned", mature=0, unsafe=1)
        self.assertEqual(stopped["decision"], "STOP")
        self.assertEqual(stopped["unsafe"], 1)
        self.assertIsNone(stopped["effort_hours_released"])

    def test_typical_gain_cannot_mask_negligible_total_reduction(self):
        result = self.evaluate(60, assisted_minutes=2410)
        self.assertEqual(result["decision"], "HOLD")
        self.assertAlmostEqual(result["median_paired_reduction"], .4)
        self.assertAlmostEqual(result["total_effort_reduction"], 50/6000)
        self.assertIn("Total effort reduction below target", result["reasons"])
        self.assertEqual(self.evaluate(60, assisted_minutes=1260)["decision"], "DISCUSS")

    def test_bad_inputs(self):
        for args in (dict(pair=0),dict(revision="other"),dict(assisted_minutes="nan"),
                     dict(unsafe=2),dict(assisted_review_minutes=70)):
            with self.assertRaises(ValueError):
                self.evaluate(2, **args)

    def test_extreme_values_and_control_characters_do_not_enter_reports(self):
        for override in (dict(workflow="one\nprivate"), dict(cost_usd="1e309"), dict(cost_usd=1e200),
                         dict(assisted_minutes="5e-324"), dict(pair="p\x00q")):
            with self.subTest(change=override), self.assertRaises(ValueError):
                self.evaluate(3, **override)
        with tempfile.TemporaryDirectory() as folder:
            link = Path(folder) / "link.csv"
            link.symlink_to(Path(__file__).resolve().parents[1] / "examples" / "trials.csv")
            with self.assertRaises(ValueError):
                readiness.analyze(link)
            with self.assertRaises(ValueError):
                readiness.assignments(link)

    def test_rehearsal(self):
        data = readiness.analyze(Path(__file__).resolve().parents[1] / "examples/trials.csv")
        self.assertEqual(data["decision"], "HOLD")
        self.assertEqual(data["effort_hours_released"], 73 / 60)
        self.assertEqual(data["incremental_usd"], 23)
