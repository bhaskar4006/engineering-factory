"""Offline tests. These never query a GitHub repository."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import dashboard


NOW = datetime(2026, 4, 24, 13, tzinfo=UTC)
REPOS = {"example/app": "Team A"}


def when(minutes):
    return (NOW - timedelta(minutes=minutes)).isoformat()


def pull(number=1, *, ready=None, state=None, decision=None, draft=False):
    events = [] if ready is None else [{"createdAt": when(ready)}]
    reviews = [] if not state else [{"submittedAt": when(30), "state": state}]
    return {
        "number": number, "title": "Change", "createdAt": when(600), "isDraft": draft,
        "reviewDecision": decision, "reviews": {"nodes": reviews},
        "timelineItems": {"nodes": events},
    }


def page(nodes, cursor=None):
    return {"nodes": nodes, "pageInfo": {"hasNextPage": cursor is not None, "endCursor": cursor}}


class ReviewQueue(unittest.TestCase):
    def test_draft_and_latest_ready_clock(self):
        self.assertEqual(dashboard.review_state(pull(draft=True))[0], "draft")
        self.assertEqual(dashboard.review_state(pull())[1], datetime.fromisoformat(when(600)))
        for state in ("APPROVED", "CHANGES_REQUESTED", None):
            with self.subTest(state=state):
                active = pull(ready=15, state=state, decision=state)
                self.assertEqual(dashboard.review_state(active), ("review", datetime.fromisoformat(when(15))))

    def test_decision_priority_and_unprotected_branch(self):
        for aggregate, last, expected in [
            ("APPROVED", "APPROVED", "approved"),
            ("REVIEW_REQUIRED", "APPROVED", "review"),
            ("CHANGES_REQUESTED", "APPROVED", "changes"),
            (None, "APPROVED", "approved"),
            (None, "CHANGES_REQUESTED", "changes"),
        ]:
            with self.subTest(aggregate=aggregate, last=last):
                state, _ = dashboard.review_state(pull(ready=60, state=last, decision=aggregate))
                self.assertEqual(state, expected)

    def test_cutoff_includes_boundary(self):
        rows = [dashboard.Item("Team A", "example/app", i, "Test", "review", NOW - timedelta(seconds=s))
                for i, s in enumerate([-20, 14399, 14400, 14401], 1)]
        doc = dashboard.render(REPOS, rows, NOW, 4, ["blocked"])
        self.assertEqual(doc.count('data-state="late"'), 2)
        self.assertEqual(doc.count('data-state="review"'), 2)
        self.assertLess(doc.index("/pull/4"), doc.index("/pull/3"))
        self.assertIn("&lt;1m", doc)

    def test_bad_owner_or_duplicate_repo(self):
        for values in [["A=one/two", "B=One/TWO"], ["=one/app"], ["one/app"],
                       ["A=../app"], ["A=example/.."], ["A=example/app?ref=1"]]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                dashboard.parse_repos(values)
        self.assertEqual(dashboard.parse_repos([" Team A = example/app "]), REPOS)

    @patch("tools.dashboard.github")
    def test_paginate_each_queue_and_deduplicate_labels(self, api):
        issue = {"number": 9, "updatedAt": when(27)}
        api.side_effect = [page([pull()], "next"), page([pull(2)]), page([], "next"),
                           page([issue]), page([issue])]
        rows = dashboard.collect(REPOS, True, ["blocked", "status:blocked"])
        self.assertEqual([r.number for r in rows], [1, 2, 9])
        self.assertEqual(rows[-1].since, datetime.fromisoformat(when(27)))
        self.assertEqual([c.kwargs["cursor"] for c in api.call_args_list],
                         [None, "next", None, "next", None])

    @patch("tools.dashboard.github")
    def test_repeated_cursor_stops_collection(self, api):
        api.return_value = page([], "loop")
        with self.assertRaises(RuntimeError):
            list(dashboard.pages("example/app", False))

    @patch("tools.dashboard.subprocess.run")
    def test_query_only_no_interpolation(self, run):
        response = {"data": {"repository": {"items": page([])}}}
        run.return_value = subprocess.CompletedProcess([], 0, json.dumps(response))
        label = 'private "label" & $(touch)'
        self.assertEqual(dashboard.collect(REPOS, False, [label]), [])
        self.assertEqual(run.call_count, 2)
        for call in run.call_args_list:
            self.assertEqual(call.args[0], ["gh", "api", "graphql", "--hostname", "github.com", "--input", "-"])
            body = json.loads(call.kwargs["input"])
            self.assertTrue(body["query"].lstrip().startswith("query "))
            self.assertNotIn(label, body["query"])
            self.assertFalse(body["variables"]["titles"])
            self.assertIn("@include(if: $titles)", body["query"])
        self.assertEqual(body["variables"]["label"], label)

    def test_escape_untrusted_content(self):
        attack = '</script><img src=x onerror=alert(0)>'
        rows = [dashboard.Item(attack, "example/app", 7, attack, "blocked", NOW)]
        doc = dashboard.render({"example/app": attack}, rows, NOW, 4, [attack])
        self.assertNotIn(attack, doc)
        self.assertIn("&lt;/script&gt;", doc)
        self.assertIn('href="https://github.com/example/app/issues/7"', doc)
        self.assertIn("default-src 'none'", doc)
        self.assertEqual(doc.count("<script>"), 1)

    def test_demo_document_is_current_and_script_matches_policy(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            path = Path(directory) / "report.html"
            self.assertEqual(dashboard.main(["--demo", "--output", str(path)]), 0)
            document = path.read_text(encoding="utf-8")
        example = Path(__file__).resolve().parents[1] / "examples/dashboard/demo.html"
        self.assertEqual(document, example.read_text(encoding="utf-8"))
        script = document.split("<script>")[1].split("</script>")[0]
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}'", document)
        self.assertEqual(document.count('data-state="late"'), 3)
        self.assertEqual(document.count('data-state="blocked"'), 2)

    @patch("tools.dashboard.subprocess.run")
    def test_demo_no_network_and_owner_only_file(self, run):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            path = Path(directory) / "snapshot.html"
            result = dashboard.main(["--demo", "--hide-titles", "--output", str(path)])
            self.assertEqual(result, 0)
            doc = path.read_text(encoding="utf-8")
            self.assertIn("Synthetic demo", doc)
            self.assertNotIn("Keep basket", doc)
            self.assertNotIn('href="https://github.com/', doc)
            self.assertIn("Team B", doc)
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            run.assert_not_called()

    @patch("tools.dashboard.subprocess.run")
    def test_partial_data_never_overwrites_or_echoes_errors(self, run):
        response = {"data": {"repository": {"items": page([])}}, "errors": [{"message": "PRIVATE"}]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.html"
            earlier = dashboard.render({"example/app": "A"}, [], NOW, 4, ["blocked", "status:blocked"])
            path.write_text(earlier, encoding="utf-8")
            for code in (0, 1):
                run.return_value = subprocess.CompletedProcess([], code, json.dumps(response), "PRIVATE")
                with self.subTest(code=code), redirect_stderr(io.StringIO()) as errors:
                    status = dashboard.main(["--repo", "A=example/app", "--output", str(path)])
                    self.assertEqual(status, 1)
                    self.assertNotIn("PRIVATE", errors.getvalue())
                    self.assertEqual(path.read_text(encoding="utf-8"), earlier)
            self.assertEqual(run.call_count, 2)

    @patch("tools.dashboard.collect", return_value=[])
    def test_even_an_empty_title_free_queue_refuses_later_expansion_before_fetching(self, collect):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            path = Path(directory) / "queue.html"
            base = ["--repo", "A=example/app", "--output", str(path)]
            self.assertEqual(dashboard.main([*base, "--hide-titles"]), 0)
            original = path.read_bytes()
            for changes in ([], ["--hide-titles", "--repo", "Other=example/other"],
                            ["--hide-titles", "--blocked-label", "waiting"]):
                self.assertEqual(dashboard.main([*base, *changes]), 1)
                self.assertEqual(original, path.read_bytes())
            self.assertEqual(collect.call_count, 1)
            self.assertEqual(dashboard.main([*base, "--hide-titles", "--review-hours", "3"]), 0)
            self.assertEqual(collect.call_count, 2)

    def test_reordered_repositories_can_refresh_but_other_teams_and_modes_cannot(self):
        first = {"example/app": "A", "example/other": "B"}
        equivalent = {"example/OTHER": "B", "Example/App": "A"}
        marker = dashboard.queue_marker(first, ["blocked", "hold"], False, True)
        self.assertEqual(marker, dashboard.queue_marker(equivalent, ["hold", "blocked"], False, True))
        self.assertNotEqual(marker, dashboard.queue_marker(first, ["hold", "blocked"], True, True))
        self.assertNotEqual(marker, dashboard.queue_marker({**first, "example/app": "C"}, ["blocked", "hold"], False, True))
        with self.assertRaises(ValueError):
            dashboard.render(first, [dashboard.Item("A", "example/app", 1, "unexpected", "review", NOW)],
                             NOW, 4, [], hide_titles=True)

    @patch("tools.dashboard.os.replace", side_effect=OSError("unwritable"))
    def test_atomic_write_failure_leaves_no_temporary_file(self, replace):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.html"
            with self.assertRaises(OSError):
                dashboard.save(path, "failed snapshot")
            self.assertEqual(list(path.parent.iterdir()), [])

    def test_missing_time_zone_is_rejected(self):
        with self.assertRaises(ValueError):
            dashboard.timestamp("2026-04-24T13:00:00")


if __name__ == "__main__":
    unittest.main()
