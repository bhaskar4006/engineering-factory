"""Tests for a bounded, advisory comparison of an already selected finalist."""
from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction
from io import StringIO
from itertools import product
import json
import unittest

from benchmarks.evolution import early, noise
from tools import confirm, lab

PLAN = (lab.EXAMPLES / "plan.json").read_bytes()
PAIRS = (lab.EXAMPLES / "pairs.csv").read_bytes()


def plan(**changes):
    return json.dumps(dict(json.loads(PLAN), **changes)).encode()


def rows(values, checks="pass"):
    header = PAIRS.splitlines()[0].decode()
    return (header + "\n" + "".join(f"p{i},latency-ms,100,{v},{checks}\n"
                                  for i, v in enumerate(values))).encode()


class Confirmation(unittest.TestCase):
    def test_exact_cutoffs(self):
        self.assertEqual(confirm.sign_tail(16, 12), Fraction(2517, 65536))
        for n in (5, 8, 10, 16, 24, 40, 100, 256):
            k = confirm.required(n)
            self.assertLessEqual(20 * confirm.sign_tail(n, k), 1)
            self.assertGreater(20 * confirm.sign_tail(n, k - 1), 1)
        self.assertEqual(noise.CUTS[16], confirm.required(16))

    def test_example_and_direction(self):
        answer = confirm.compare(PLAN, PAIRS)
        self.assertEqual(answer["decision"], "DISCUSS")
        self.assertEqual(answer["wins"], 12)
        self.assertEqual(answer["worst_case"], "workload-11")
        self.assertEqual(len(answer["data_sha256"]), 64)
        self.assertEqual(confirm.compare(plan(direction="higher"), rows([104] * 16))["wins"], 16)
        self.assertEqual(confirm.compare(PLAN, rows([97] * 16))["wins"], 0)
        tiny = rows(["96.999999999999999999"] * 12 + [97] * 4)
        self.assertEqual(confirm.compare(PLAN, tiny)["wins"], 12)

    def test_never_announces_early_success_or_a_partial_p(self):
        for values, expected in [([96] * 15, "HOLD"), ([97] * 4, "HOLD"),
                                 ([97] * 5, "KEEP"), ([97] * 16, "KEEP")]:
            report = confirm.compare(PLAN, rows(values))
            self.assertEqual(report["decision"], expected)
            self.assertEqual(report["p_one_sided"] is None, len(values) < 16)

    def test_required_check_and_limit_veto_positive_results(self):
        for data in (rows([91] * 15 + [111]), rows([95] * 16, "fail"),
                     rows([111]), rows([98], "fail")):
            self.assertEqual(confirm.compare(PLAN, data)["decision"], "STOP")
        self.assertEqual(confirm.compare(PLAN, rows([90] * 15 + [110]))["decision"], "DISCUSS")

    def test_invalid_inputs_and_mismatches_fail_closed(self):
        for data in (b"", rows([90] * 17), PAIRS + PAIRS.splitlines(keepends=True)[1],
                     PAIRS.replace(b"idea-06", b"idea-07"), PAIRS.replace(b"latency-ms", b"cpu"),
                     rows(["Infinity"]), rows([0]), rows([90], "skip"), rows([90], "PASS"),
                     PAIRS.replace(b"workload-01", b"=1+3"), b"x" * (confirm.DATA_BYTES + 1)):
            with self.assertRaises(ValueError):
                confirm.compare(PLAN, data)
        for raw in (b"{}", b"[]", b"[" * 200, b" " * (confirm.PLAN_BYTES + 1),
                    PLAN.replace(b"{", b'{"pairs":19,'), plan(direction="unknown"),
                    plan(extra=1), plan(pairs=True), plan(pairs=4), plan(pairs=257),
                    plan(baseline="case"), plan(candidate="current"), plan(metric=2),
                    plan(minimum_gain_pct=-1), plan(minimum_gain_pct=0.0000000001),
                    plan(max_loss_pct=False), plan(minimum_gain_pct=float("nan"))):
            with self.assertRaises(ValueError):
                confirm.compare(raw, PAIRS)

    def test_all_16_pair_paths_match_fixed_rule(self):
        advanced = 0
        for signs in product((0, 1), repeat=16):
            fixed, _, early_exit = early.outcomes(signs)
            self.assertEqual(fixed[0], early_exit[0])
            if early_exit[0]:
                advanced += 1
                self.assertEqual(early_exit[1], 16)
        self.assertEqual(advanced, 2517)

    def test_peeking_contrast(self):
        d = noise.decisions(6, [6] * 5 + [0] * 11)
        self.assertTrue(d["peek"])
        self.assertFalse(d["fixed"])
        self.assertEqual(noise.simulate("normal", "boundary", 67, 50),
                         noise.simulate("normal", "boundary", 67, 50))

    def test_command(self):
        args = [str(lab.EXAMPLES / f) for f in ("plan.json", "pairs.csv")]
        with redirect_stdout(StringIO()) as stream:
            confirm.main(args[:1])
        self.assertIn("12 of 16", stream.getvalue())
        preview = confirm.preview(PLAN)
        self.assertEqual(preview["misses_to_stop"], 5)
        self.assertEqual(preview["plan_sha256"], confirm.compare(PLAN, PAIRS)["plan_sha256"])
        with redirect_stdout(StringIO()) as stream:
            confirm.main(args + ["--json"])
        self.assertEqual(json.loads(stream.getvalue()), confirm.compare(PLAN, PAIRS))
        with redirect_stdout(StringIO()) as stream:
            confirm.main(args)
        self.assertIn("Advisory only", stream.getvalue())
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            confirm.main(args[::-1])
