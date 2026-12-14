"""Manual retrospective checks using synthetic aggregate counts only."""
from contextlib import chdir, redirect_stdout, redirect_stderr
from datetime import date
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import retro

MARCH = date(2024, 3, 1)
MONTH = "2024-02"


class Calendar(unittest.TestCase):
    def test_last_closed_month_leap_year_and_january(self):
        self.assertEqual({"period": MONTH, "from": "2024-02-01", "through": "2024-02-29",
                          "days": 29}, retro.period(today=MARCH))
        self.assertEqual("2023-12", retro.period(today=date(2024, 1, 31))["period"])
        self.assertEqual(28, retro.period(today=date(2025, 3, 20))["days"])

    def test_iso_year_does_not_follow_calendar_year(self):
        w = retro.period(week="2020-W53", today=date(2021, 1, 4))
        self.assertEqual(("2020-12-28", "2021-01-03"), (w["from"], w["through"]))
        self.assertEqual("2019-12-30", retro.period(week="2020-W01", today=MARCH)["from"])
        with self.assertRaises(retro.Stop):
            retro.period(week="2020-W53", today=date(2021, 1, 3))

    def test_malformed_incomplete_and_future_windows(self):
        for month in ("2024-03", "2024-04", "2020-13", "2024-2", "0000-02", "../../"):
            with self.assertRaises(retro.Stop):
                retro.period(month, today=MARCH)
        for week in ("2024-W09", "2024-W10", "2021-W53", "2020-W0", "2023-W00", "9999-W52"):
            with self.assertRaises(retro.Stop):
                retro.period(week=week, today=MARCH)
        with self.assertRaises(retro.Stop):
            retro.period(month=MONTH, week="2024-W01", today=MARCH)


class Selection(unittest.TestCase):
    def setUp(self):
        self.data = retro.load(retro.EXAMPLES / "month.json")
        self.window = retro.period(MONTH, today=MARCH)
        self.record = retro.select(self.data, self.window)
        self.trial = retro.load(retro.EXAMPLES / "holdout.json")

    def test_one_proposal_and_stable_tie_break(self):
        self.assertEqual("unclear_acceptance", self.record["selection"]["candidate"])
        self.data["problems"]["missing_context"] = {"affected": 9, "days": 6}
        self.assertEqual("missing_context", retro.select(self.data, self.window)["selection"]["candidate"])
        self.data["problems"]["late_feedback"] = {"affected": 9, "days": 6}
        self.assertEqual("late_feedback", retro.select(self.data, self.window)["selection"]["candidate"])

    def test_sparse_or_single_day_keep(self):
        self.data.update(items=9)
        self.assertEqual("KEEP", retro.select(self.data, self.window)["selection"]["decision"])
        self.data.update(items=10, problems={"scope_creep": {"affected": 10, "days": 1}})
        self.assertIsNone(retro.select(self.data, self.window)["selection"]["candidate"])
        self.data.update(problems={})
        sparse = retro.select(self.data, self.window)
        with self.assertRaises(retro.Stop):
            retro.evaluate(sparse, self.trial)

    def test_structure_counts_and_period(self):
        for row in ({"affected": 43, "days": 2}, {"affected": 1, "days": 2},
                    {"affected": 20, "days": 0}, {"affected": 40, "days": 30},
                    {"affected": -1, "days": 1}, {"affected": True, "days": 1},
                    {"affected": 3.4, "days": 2}, {"affected": 3, "days": 1, "author": "x"}):
            with self.assertRaises(retro.Stop):
                retro.select(self.data | {"problems": {"scope_creep": row}}, self.window)
        with self.assertRaises(retro.Stop):
            retro.select(self.data | {"period": "2023-03"}, self.window)

    def test_holdout_is_frozen_and_independent(self):
        for change in ({"selection_sha256": "wrong"}, {"fresh_cases": False},
                       {"same_checks": 1}, {"other_regressions": 19}, {"introduced": 14},
                       {"baseline_minutes": 0}, {"notes": "private"}, {"pairs": "18"}):
            with self.assertRaises(retro.Stop):
                retro.evaluate(self.record, self.trial | change)

    def test_decisions_and_boundary_values(self):
        def choice(**changes):
            return retro.evaluate(self.record, self.trial | changes)["decision"]
        self.assertEqual("DISCUSS", choice())
        self.assertEqual("DISCUSS", choice(baseline_minutes=100, trial_minutes=110))
        self.assertEqual("KEEP", choice(pairs=11))
        self.assertEqual("KEEP", choice(fixed=1, introduced=0))
        self.assertEqual("KEEP", choice(fixed=4, introduced=1, both=10))
        self.assertEqual("DISCUSS", choice(fixed=4, introduced=1, both=8))
        self.assertEqual("ROLLBACK", choice(introduced=7))
        self.assertEqual("ROLLBACK", choice(baseline_minutes=100, trial_minutes=111))
        self.assertEqual("ROLLBACK", choice(pairs=10, other_regressions=1))

    def test_expose_new_occurrences_even_when_the_total_improves(self):
        trial = self.trial | dict(pairs=12, fixed=6, introduced=3, both=0)
        result = retro.evaluate(self.record, trial)
        self.assertEqual("DISCUSS", result["decision"])
        self.assertEqual({"pairs": 12, "fixed": 6, "introduced": 3, "unaffected": 3, "persistent": 0},
                         result["outcomes"])
        self.assertIn("serious harm", result["caution"])
        unchanged = retro.evaluate(self.record, trial | dict(fixed=0, introduced=0, both=12))
        self.assertEqual(0, unchanged["outcomes"]["unaffected"])
        self.assertEqual(12, unchanged["outcomes"]["persistent"])
        self.assertIsNone(unchanged["caution"])


class Commands(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "private"
        self.selection = self.out / MONTH / "selection.json"
        self.trial = retro.EXAMPLES / "holdout.json"
        self.args = ["run", str(retro.EXAMPLES / "month.json"), "--out", str(self.out)]

    def invoke(self, *args):
        with redirect_stdout(StringIO()) as output, redirect_stderr(StringIO()) as err:
            status = retro.main(list(args), today=MARCH)
        return status, output.getvalue(), err.getvalue()

    def test_demo_has_no_writes_or_external_execution(self):
        with chdir(self.root), patch("subprocess.Popen", side_effect=AssertionError), \
                patch("socket.socket", side_effect=AssertionError):
            status, text, _ = self.invoke("demo")
        self.assertEqual(0, status)
        self.assertIn("8 → 3", text)
        self.assertIn("18 pairs", text)
        self.assertIn("Fixed 6 • introduced 1 • unaffected 9 • persistent 2", text)
        self.assertIn("newly affected", text)
        self.assertEqual([], list(self.root.iterdir()))

    def test_quiet_month_and_week_leave_the_period_available(self):
        for flag, period, example in [("--month", MONTH, "month.json"), ("--week", "2020-W53", "week.json")]:
            root = self.root / period
            flags = [flag, period, "--out", str(root)]
            status, template, _ = self.invoke("template", flag, period)
            self.assertEqual(0, status)
            source = self.root / "counts.json"
            for payload in [json.loads(template), {"period": period, "items": 17, "problems": {}}]:
                source.write_text(json.dumps(payload))
                status, text, _ = self.invoke("run", str(source), *flags)
                self.assertEqual(0, status)
                self.assertIn("PREVIEW", text)
                self.assertFalse(root.exists())
            run = ["run", str(retro.EXAMPLES / example), *flags]
            self.assertEqual(0, self.invoke(*run)[0])
            self.assertTrue((root / period / "selection.json").exists())
            self.assertEqual(2, self.invoke(*run)[0])

    def test_month_and_evaluation_are_create_once(self):
        self.assertEqual(0, self.invoke(*self.args)[0])
        self.assertEqual(0, self.selection.stat().st_mode & 0o077)
        self.assertEqual(0, self.selection.parent.stat().st_mode & 0o077)
        previous = self.selection.read_bytes()
        self.assertEqual(2, self.invoke(*self.args, "--month", MONTH)[0])
        self.assertEqual(previous, self.selection.read_bytes())
        template = self.selection.parent / "holdout.template.json"
        self.assertEqual(2, self.invoke("evaluate", str(self.selection), str(template))[0])
        args = ["evaluate", str(self.selection), str(self.trial)]
        self.assertEqual(0, self.invoke(*args)[0])
        result = self.selection.parent / "evaluation.json"
        recorded = result.read_bytes()
        self.assertEqual(2, self.invoke(*args)[0])
        self.assertEqual(recorded, result.read_bytes())
        self.assertEqual("DISCUSS", json.loads(recorded)["decision"])
        self.assertEqual(9, json.loads(recorded)["outcomes"]["unaffected"])
        self.assertIn("serious harm", json.loads(recorded)["caution"])

    def test_weekly_keep_has_no_holdout(self):
        args = ["run", str(retro.EXAMPLES / "week.json"), "--week", "2020-W53", "--out", str(self.out)]
        self.assertEqual(0, self.invoke(*args)[0])
        self.assertEqual(2, self.invoke(*args)[0])
        self.assertEqual(["selection.json"], [p.name for p in (self.out / "2020-W53").iterdir()])

    def test_does_not_echo_identifiers_or_read_unsupported_data(self):
        source = self.root / "private@example.invalid.json"
        for body in (b'{"user":"private@example.invalid"}', b'{"items":1,"items":1}',
                     b'{"items": NaN}', b'{"items": 12.25}', b'{}' * 9000, b'\xff'):
            source.write_bytes(body)
            status, out, err = self.invoke("run", str(source), "--out", str(self.out))
            self.assertEqual(2, status)
            self.assertNotIn("private@example", out + err)
            self.assertFalse(self.out.exists())
        link = self.root / "link"
        link.symlink_to(retro.EXAMPLES / "month.json")
        self.assertEqual(2, self.invoke("run", str(link), "--out", str(self.out))[0])

    def test_changed_selection_cannot_evaluate(self):
        self.assertEqual(0, self.invoke(*self.args)[0])
        data = retro.load(self.selection)
        data["selection"]["candidate"] = "scope_creep"
        self.selection.write_text(json.dumps(data))
        self.assertEqual(2, self.invoke("evaluate", str(self.selection), str(self.trial))[0])
        self.assertFalse((self.selection.parent / "evaluation.json").exists())

    def test_template_follows_default_period(self):
        code, output, _ = self.invoke("template")
        self.assertEqual(0, code)
        self.assertEqual(MONTH, json.loads(output)["period"])
        self.assertEqual(set(retro.ACTIONS), set(json.loads(output)["problems"]))


if __name__ == "__main__":
    unittest.main()
