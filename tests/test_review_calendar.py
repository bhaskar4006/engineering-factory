"""Review windows are optional. All examples run without GitHub."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import dashboard
from tools import review_calendar as clock


EXAMPLE = Path(__file__).resolve().parents[1] / "examples/dashboard/calendar.json"
NOW = datetime(2026, 4, 24, 13, tzinfo=UTC)


def schedule(**changes):
    row = {"zone": "America/Los_Angeles", "weekdays": [1, 2, 3, 4, 5],
           "shifts": [["09:00", "12:00"], ["13:00", "17:00"]], "overrides": {}}
    return clock.Schedule({**row, **changes}, date(2026, 3, 1), date(2026, 11, 30))


class CalendarMath(unittest.TestCase):
    def test_weekend_crosses_clock_change(self):
        rule = schedule()
        for friday, monday, hours in [("03-06", "03-09", 64), ("10-30", "11-02", 66),
                                      ("04-17", "04-20", 65)]:
            with self.subTest(friday=friday):
                a = datetime.fromisoformat("2026-" + friday + "T16:30").replace(tzinfo=rule.zone)
                b = datetime.fromisoformat("2026-" + monday + "T09:30").replace(tzinfo=rule.zone)
                self.assertEqual((b.astimezone(UTC) - a.astimezone(UTC)).total_seconds(), hours * 3600)
                self.assertEqual(rule.seconds(a, b), 3600)

    def test_actual_sunday_hours_on_short_and_long_days(self):
        rule = schedule(weekdays=[7], shifts=[["00:00", "04:00"]])
        for instant, hours in [("2026-03-08T08:00Z", 3), ("2026-11-01T07:00Z", 5)]:
            a = datetime.fromisoformat(instant)
            self.assertEqual(rule.seconds(a, a + timedelta(hours=6)), hours * 3600)

    def test_invalid_or_ambiguous_shift_boundary_needs_override(self):
        for d, time in [("2026-03-08", "02:10"), ("2026-11-01", "01:40")]:
            with self.subTest(day=d), self.assertRaisesRegex(clock.Invalid, "ambiguous"):
                schedule(overrides={d: [[time, "07:00"]]})

    def test_holiday_and_extra_coverage_in_half_hour_zone(self):
        rule = schedule(zone="Asia/Kolkata", overrides={
            "2026-04-24": [], "2026-04-25": [["22:00", "24:00"]], "2026-04-26": [["00:00", "01:30"]]})
        a = datetime.fromisoformat("2026-04-24T00:00+05:30")
        end = datetime.fromisoformat("2026-04-26T01:30+05:30")
        self.assertEqual(rule.seconds(a, end), 12600)
        self.assertEqual(rule.seconds(end - timedelta(seconds=9), end + timedelta(seconds=25)), 9)
        self.assertEqual(rule.seconds(end, end), 0)

    def test_invalid_schedules(self):
        for update in ({"shifts": [["08:00", "11:00"], ["10:00", "19:00"]]},
                       {"shifts": [["22:00", "05:00"]]}, {"shifts": [["24:01", "24:03"]]},
                       {"shifts": []}, {"weekdays": [True]}, {"weekdays": [2, 2]},
                       {"weekdays": [0]}, {"overrides": {"2024-01-01": []}}, {"extra": 1}):
            with self.subTest(update=update), self.assertRaises(clock.Invalid):
                schedule(**update)

    def test_no_implicit_conversions_or_uncovered_time(self):
        rule = schedule()
        for t in [NOW + timedelta(days=1), NOW.replace(tzinfo=None), NOW.replace(year=2025)]:
            with self.assertRaises(clock.Invalid):
                rule.seconds(t, NOW)

    def test_queue_preserves_actual_time_across_reviews_and_blocks(self):
        repos, items = dashboard.sample(NOW, True)
        doc = dashboard.render(repos, items, NOW, 4, ["blocked"], True, clock.load(EXAMPLE, True))
        self.assertEqual(doc.count('data-state="late"'), 1)
        self.assertEqual(doc.count('data-state="review"'), 5)
        self.assertEqual(doc.count('data-state="blocked"'), 2)
        self.assertIn("4h 00m\n        <small>Scheduled · 6h 06m elapsed", doc)
        self.assertIn("0m\n        <small>Scheduled · 8h 47m elapsed", doc)
        self.assertEqual(doc.count("Scheduled · "), 6)
        self.assertIn("1d 9h", doc)
        for token in ("America/Los_Angeles", "Asia/Kolkata", "2026-04-15"):
            self.assertNotIn(token, doc)
        self.assertLess(doc.index("sync #238"), doc.index("checkout #91"))
        self.assertLess(doc.index("checkout #91"), doc.index("checkout #92"))

    def test_inclusive_threshold_with_seconds_and_no_unescaped_age(self):
        rules = {"A": schedule(zone="UTC", shifts=[["08:00", "14:00"]])}
        items = [dashboard.Item("A", "org/a", n, "", "review", NOW - timedelta(seconds=s))
                 for n, s in enumerate([14400, 14399, 15], 1)]
        doc = dashboard.render({"org/a": "A"}, items, NOW, 4, [], False, rules)
        self.assertEqual(doc.count('data-state="late"'), 1)
        self.assertIn("&lt;1m\n        <small>Scheduled · &lt;1m elapsed", doc)
        self.assertIn("/pull/1", doc)

    def test_missing_or_stale_team_even_if_no_pending_items(self):
        for rules in ({}, {"A": schedule()}):
            with self.assertRaises(ValueError):
                dashboard.render({"org/a": "A"}, [], NOW.replace(year=2027), 4, [], False, rules)


class CalendarCLI(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "configuration.json"
        self.out = self.path.with_name("queue.html")
        self.fixture = json.loads(EXAMPLE.read_text(encoding="utf8"))

    def generate(self, *args, path=EXAMPLE):
        with redirect_stderr(StringIO()) as errors, redirect_stdout(StringIO()):
            result = dashboard.main([*args, "--calendar", str(path), "--output", str(self.out)])
        self.assertNotIn("PRIVATE", errors.getvalue())
        return result

    @patch("tools.dashboard.github")
    def test_demo_replaces_own_queue_and_respects_title_suppression(self, api):
        self.assertEqual(self.generate("--demo"), 0)
        self.assertIn("Keep basket", self.out.read_text(encoding="utf8"))
        self.assertEqual(self.generate("--demo", "--hide-titles"), 0)
        self.assertNotIn("Keep basket", self.out.read_text(encoding="utf8"))
        self.assertEqual(self.generate("--repo", "A=example/app"), 1)
        api.assert_not_called()

    @patch("tools.dashboard.collect")
    def test_local_github_shaped_input_and_duplicate_refresh(self, collect):
        # Cover a real-shaped call across a capture that is 05:00 on the next local day.
        inside = self.fixture.copy()
        inside["synthetic"] = False
        self.path.write_text(json.dumps(inside), encoding="utf8")
        collect.return_value = [dashboard.Item("Team B", "example/test", 4, "", "review",
                                               datetime.fromisoformat("2026-04-24T06:54Z"))]
        captured = datetime.fromisoformat("2026-04-24T23:30Z")
        with patch("tools.dashboard.datetime") as mocked:
            mocked.now.return_value = captured
            for _ in range(2):
                self.assertEqual(self.generate("--repo", "Team B=example/test", "--hide-titles",
                                               path=self.path), 0)
        doc = self.out.read_text(encoding="utf8")
        self.assertIn("GitHub snapshot", doc)
        self.assertIn("4h 00m", doc)
        self.assertIn("https://github.com/example/test/pull/4", doc)
        self.assertIn("Scheduled · 16h 36m elapsed", doc)

    def test_incomplete_coverage_or_unknown_zone_preserves_report(self):
        self.assertEqual(self.generate("--demo"), 0)
        original = self.out.read_bytes()
        for key, new in [("zone", "PRIVATE/Nowhere"), ("zone", "../PRIVATE"), ("weekdays", [10])]:
            data = deepcopy(self.fixture)
            data["teams"]["Team B"][key] = new
            self.path.write_text(json.dumps(data), encoding="utf8")
            self.assertEqual(self.generate("--demo", path=self.path), 1)
            self.assertEqual(original, self.out.read_bytes())
        for update in [{"from": "2026-04-25"}, {"through": "2026-04-23"}, {"synthetic": False},
                       {"schema": True}, {"through": "2030-01-01"}, {"extra": "PRIVATE"}]:
            self.path.write_text(json.dumps({**self.fixture, **update}), encoding="utf8")
            self.assertEqual(self.generate("--demo", path=self.path), 1)
            self.assertEqual(original, self.out.read_bytes())

    def test_duplicate_property_size_encoding_and_links(self):
        for raw in [b'{"schema":1,"schema":1}', b'X' * 262145, b'\xff']:
            self.path.write_bytes(raw)
            with self.assertRaises(clock.Invalid):
                clock.load(self.path, True)
        self.path.unlink()
        self.path.symlink_to(EXAMPLE)
        with self.assertRaises(clock.Invalid):
            clock.load(self.path, True)

    def test_reject_other_outputs_and_modes_even_when_html(self):
        for text in ('<html>Another report</html>', '<title>Review queue · GitHub snapshot</title>'):
            self.out.write_text(text, encoding="utf8")
            self.assertEqual(self.generate("--demo"), 1)
            self.assertEqual(self.out.read_text(encoding="utf8"), text)
        self.out.unlink()
        self.out.symlink_to(self.path)
        self.assertEqual(self.generate("--demo"), 1)
        self.assertTrue(self.out.is_symlink())


if __name__ == "__main__":
    unittest.main()
