"""Public behavior checks for the offline lab. No network or external commands."""

from contextlib import redirect_stderr, redirect_stdout
import csv
from io import StringIO
import json
import unittest

from tools import lab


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
    def test_exact_twenty_percent_survives_decimal_durations(self):
        # Moving a failing 12ms check ahead of a passing 3ms check saves 3/15.
        def order(duration):
            rows = [lab.CHECKS]
            for build in range(25):
                rows.append(f"{build},first,{duration},pass")
                rows.append(f"{build},second,0.012,fail")
            return lab.order_report(("\n".join(rows) + "\n").encode())
        result = order("0.003")
        self.assertEqual(result["mean_seconds"], [0.015, 0.012])
        self.assertEqual(result["median_reduction_pct"], 20)
        self.assertEqual(result["decision"], "DISCUSS")
        self.assertEqual(order("0.002999999")["decision"], "KEEP")
        self.assertEqual(order("0.003000001")["decision"], "DISCUSS")
        json.dumps(result, allow_nan=False)

    def test_limit_duration_precision_before_computing_ratios(self):
        for bad in ["NaN", "inf", "1e9999", "1e-9999", "2_0", "0.1234567891234567891", "1" * 65]:
            with self.assertRaises(ValueError):
                lab.positive(bad)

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
        self.assertEqual(1, len(result["datasets"]))
        self.assertEqual("serial-check-order", result["datasets"][0]["reports"][0]["experiment"])

    def test_measure_to_order(self):
        with redirect_stdout(StringIO()) as stream:
            lab.main(["measure"])
        report = lab.analyze("order", stream.getvalue().encode())["reports"][0]
        self.assertEqual(60, report["train_builds"] + report["holdout_builds"])

    def test_order_matches_demo(self):
        with redirect_stdout(StringIO()) as stream:
            lab.main(["order", str(lab.EXAMPLES / "checks.csv"), "--json"])
        result = json.loads(stream.getvalue())
        self.assertFalse(result["synthetic_demo"])
        self.assertEqual(1, len(result["datasets"]))
        self.assertEqual("contracts", result["datasets"][0]["reports"][0]["proposed"][0])

    def test_no_implicit_columns_or_empty_rows(self):
        with self.assertRaises(ValueError):
            lab.order_report((lab.CHECKS + "\n").encode())
        with self.assertRaises(ValueError):
            lab.order_report((lab.CHECKS + ",extra\n").encode())
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as stopped:
            lab.main(["order", str(lab.EXAMPLES)])
        self.assertEqual(stopped.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
