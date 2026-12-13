"""Public behavior checks for the offline lab. No network or real team data."""

from contextlib import redirect_stderr, redirect_stdout
import csv
from io import StringIO
import json
import unittest

import lab


def trace(*pairs):
    """One red check per build. Each pair gives the index of the red check and duration."""
    out = StringIO()
    writer = csv.writer(out)
    writer.writerow(lab.CHECKS.split(","))
    for index, (red, delay) in enumerate(pairs, 1):
        for name, runtime in [("long", 100), ("short", delay)]:
            writer.writerow((index, name, runtime, "fail" if name == red else "pass"))
    return out.getvalue().encode()


class SerialChecks(unittest.TestCase):
    def test_demonstration(self):
        result = lab.order_report((lab.EXAMPLES / "checks.csv").read_bytes())
        self.assertEqual("DISCUSS", result["decision"])
        self.assertCountEqual(result["current"], result["proposed"])
        self.assertEqual(result["proposed"][0], "contracts")
        self.assertEqual(result["pairs"], result["holdout_red"])
        self.assertEqual(result["train_builds"] + result["holdout_builds"], 40)

    def test_real_checks_have_repeatable_outcomes(self):
        out = StringIO()
        lab.measure(out)
        data = out.getvalue().encode()
        names, runs = lab.parse_checks(data)
        self.assertEqual(["payload", "schema", "tag"], names)
        self.assertEqual(60, len(runs))
        self.assertEqual(30, sum(r["tag"][1] for r in runs))
        self.assertEqual(12, sum(r["schema"][1] for r in runs))
        self.assertEqual(3, sum(r["payload"][1] for r in runs))
        self.assertTrue(all(value > 0 for run in runs for value, _ in run.values()))

    def test_never_tunes_on_holdout_and_tail_can_veto(self):
        history = [("short", 1)] * 30
        fast = lab.order_report(trace(*history, *[("short", 1)] * 20))
        slow = lab.order_report(trace(*history, *[("short", 1)] * 17, *[("long", 50)] * 3))
        self.assertEqual(fast["proposed"], slow["proposed"])
        self.assertEqual(fast["decision"], "DISCUSS")
        self.assertGreater(slow["median_reduction_pct"], 90)
        self.assertEqual("STOP", slow["decision"])

    def test_no_promotion_from_ties_or_thin_data(self):
        self.assertEqual("KEEP", lab.order_report(trace(*[("long", 2)] * 25))["decision"])
        for case in [[("short", 1)] * 12, [("none", 1)] * 60,
                     [("none", 1)] * 30 + [("short", 1)] * 20]:
            self.assertEqual("HOLD", lab.order_report(trace(*case))["decision"])

    def test_preserves_gates(self):
        clean = trace(("long", 1), ("short", 1))
        for corrupted in [clean.rsplit(b"\n", 2)[0], clean.replace(b"short", b"long"),
                          clean.replace(b"pass", b"skipped"), clean.replace(b"1,long", b"3,long"),
                          clean.replace(b"short", b"echo hello")]:
            with self.assertRaises(ValueError):
                lab.order_report(corrupted)

    def test_bad_duration(self):
        for value in [b"NaN", b"Infinity", b"1e-300", b"-1", b"zero", b"0"]:
            with self.assertRaises(ValueError):
                lab.order_report(trace(("long", 1), ("short", 1)).replace(b",100,", b"," + value + b","))


class Reviews(unittest.TestCase):
    def setUp(self):
        self.data = (lab.EXAMPLES / "pilot.csv").read_bytes()
        self.phases = lab.parse_pilot(self.data)["A"]
        self.pilot = self.phases["pilot"]
        self.first = self.pilot[min(self.pilot)]

    def report(self):
        return lab.team_report("A", self.phases)

    def test_separate_team_decisions(self):
        a, b = lab.analyze("team", self.data)["reports"]
        self.assertEqual(("A", "DISCUSS"), (a["team"], a["decision"]))
        self.assertEqual(("B", "STOP"), (b["team"], b["decision"]))
        self.assertEqual(2, len(b["reasons"]))
        self.assertEqual([35, 35], a["eligible"])
        self.assertEqual([165, 112], a["daily_medians_minutes"])
        self.assertGreater(b["median_reduction_pct"], 20)

    def test_stop_signal_works_even_before_end_of_trial(self):
        self.first["stop"] = True
        self.pilot.pop(max(self.pilot))
        self.assertEqual(self.report()["decision"], "STOP")

    def test_guardrails(self):
        for field in ("load", "rework", "escalations"):
            old = self.first[field]
            self.first[field] = old + (120 if field == "load" else 1)
            self.assertEqual(self.report()["decision"], "STOP")
            self.first[field] = old
        self.first["reviewed"] -= 1
        self.assertEqual(self.report()["decision"], "HOLD")

    def test_unmatched_or_incomplete_data(self):
        del self.pilot[max(self.pilot)]
        self.assertEqual(self.report()["decision"], "HOLD")
        self.pilot.clear()
        self.assertEqual(self.report()["decision"], "HOLD")

    def test_unreviewed_date_and_overlaps(self):
        header = (lab.PILOT + "\n").encode()
        row = b"A,baseline,2026-02-02,1,0,,0,0,0,0\n"
        self.assertEqual("HOLD", lab.analyze("team", header + row)["reports"][0]["decision"])
        for bad in [row + row, row + row.replace(b"baseline", b"pilot"),
                    row.replace(b"02-02", b"13-01"), row.replace(b"baseline", b"personal"),
                    row.replace(b"1,0,,", b"1,2,20,"),
                    row + b"A,pilot,2026-01-01,1,1,10,0,0,2,0\n"]:
            with self.assertRaises(ValueError):
                lab.analyze("team", header + bad)


class Interface(unittest.TestCase):
    def test_sign_interval(self):
        # n=10 uses the second and ninth order statistics.
        result = lab.paired([100] * 10, list(range(90, 100)))
        self.assertEqual([2, 9], result["interval_pct"])
        self.assertEqual(5.5, result["median_reduction_pct"])
        self.assertIsNone(lab.paired([2], [1])["interval_pct"])

    def test_demo_json_is_reproducible(self):
        outputs = []
        for _ in range(2):
            with redirect_stdout(StringIO()) as stream:
                lab.main(["demo", "--json"])
            outputs.append(stream.getvalue())
        self.assertEqual(outputs[0], outputs[1])
        result = json.loads(outputs[0])
        self.assertTrue(result["synthetic_demo"])
        self.assertEqual(2, len(result["datasets"]))

    def test_no_implicit_columns_or_empty_rows(self):
        with self.assertRaises(ValueError):
            lab.order_report((lab.CHECKS + "\n").encode())
        with self.assertRaises(ValueError):
            lab.parse_pilot((lab.PILOT + ",name\n").encode())
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as stopped:
            lab.main(["team", str(lab.EXAMPLES / "checks.csv")])
        self.assertEqual(stopped.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
