"""Run locally with python3 -m unittest -v test_release. No live API calls."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import random
import unittest
from unittest.mock import patch

import factory
from tools import release


SAMPLE = Path(__file__).resolve().parents[1] / "examples/release.json"
REPO = "sample-org/greeter"


class FakeHub:
    def __init__(self):
        self.info = dict(full_name=REPO, private=True, archived=False, disabled=False, has_issues=True)
        self.rows = []
        self.writes = []

    def __call__(self, endpoint, payload=None):
        base = f"repos/{REPO}"
        if payload is not None:
            assert endpoint == base + "/issues"
            assert set(payload) == {"title", "body"}
            self.writes.append(deepcopy(payload))
            row = dict(number=42 + len(self.rows) * 3, state="open", **payload)
            self.rows.append(row)
            return row
        if endpoint == base:
            return self.info
        assert endpoint.startswith(base + "/issues?state=all&per_page=100&")
        page = int(endpoint.split("&page=")[1])
        return self.rows[100 * (page - 1):100 * page]


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.hub = FakeHub()
        mock = patch.object(release, "api", side_effect=self.hub)
        self.api = mock.start()
        self.addCleanup(mock.stop)

    def test_offline_preview_by_default(self):
        output = StringIO()
        with redirect_stdout(output):
            result = release.main([str(SAMPLE), "--json"])
        self.assertEqual(result, 0)
        preview = json.loads(output.getvalue())
        self.assertEqual(preview["mode"], "offline")
        self.assertEqual([row["wave"] for row in preview["items"]], [1, 1, 2])
        self.assertEqual(preview["items"][2]["requires"], ["blank-names", "walkthrough"])
        self.assertIn("pending(blank-names)", preview["items"][2]["body"])
        self.api.assert_not_called()

    def test_wrong_arguments_cannot_write(self):
        for argv in (["--publish"], ["--limit", "0"], ["--repo", "owner/.."],
                     ["--repo", "x/y?a=foo"], ["--repo", "owner/repo/../other"]):
            with self.subTest(argv=argv), redirect_stderr(StringIO()):
                self.assertEqual(release.main([str(SAMPLE), *argv]), 1)
        self.api.assert_not_called()

    def test_publish_cannot_be_abbreviated(self):
        with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
            release.main([str(SAMPLE), "--repo", REPO, "--pub"])
        self.api.assert_not_called()

    def test_reconcile_and_publish(self):
        preview = release.run(self.plan, REPO)
        self.assertEqual(preview["items"][0]["action"], "would create")
        self.assertEqual(self.hub.writes, [])
        result = release.run(self.plan, REPO, publish=True)
        self.assertEqual(len(self.hub.writes), 3)
        self.assertEqual([factory.dependencies(row["body"]) for row in result["items"]],
                         [[], [], [42, 45]])
        self.assertNotIn("pending(", json.dumps(self.hub.writes))
        self.hub.rows[0].update(state="closed", state_reason="completed")
        self.hub.rows[0]["body"] = self.hub.rows[0]["body"].replace("\n", "\r\n")
        again = release.run(self.plan, REPO, publish=True)
        self.assertEqual(len(self.hub.writes), 3)
        self.assertEqual(again["items"][0]["action"], "reuse closed")

    def test_partial_publication_resume_with_pagination(self):
        self.hub.rows = [{"title": "", "body": None} for _ in range(99)]
        self.hub.rows.append({"pull_request": {}, "title": "[greeting-v1/blank-names] unrelated"})
        first = release.run(self.plan, REPO, True, limit=1)
        self.assertEqual(len(first["items"]), 1)
        self.assertEqual(len(self.hub.writes), 1)
        finished = release.run(self.plan, REPO, True)
        self.assertEqual(len(self.hub.writes), 3)
        self.assertEqual(finished["items"][0]["action"], "reuse open")
        self.assertEqual(factory.dependencies(finished["items"][2]["body"]), [342, 345])

    def test_existing_drift_before_any_writes(self):
        release.run(self.plan, REPO, True, limit=2)
        self.hub.rows.pop(0)
        # A later existing ticket has changed. Do not backfill the earlier one.
        self.hub.rows[0]["body"] = "edited"
        with self.assertRaisesRegex(release.PlanError, "differs"):
            release.run(self.plan, REPO, True)
        self.assertEqual(len(self.hub.writes), 2)

    def test_conflicting_markers_and_missing_upstream(self):
        release.run(self.plan, REPO, True)
        self.hub.rows.append(self.hub.rows[0].copy())
        with self.assertRaisesRegex(release.PlanError, "duplicate"):
            release.run(self.plan, REPO, True)
        self.hub.rows.pop()
        self.hub.rows.pop(0)
        with self.assertRaisesRegex(release.PlanError, "published issue"):
            release.run(self.plan, REPO, True)
        self.assertEqual(len(self.hub.writes), 3)

    def test_wrong_target(self):
        for field, value in [("private", False), ("full_name", "other/repo"), ("archived", True),
                             ("disabled", True), ("has_issues", False)]:
            with self.subTest(field=field), patch.dict(self.hub.info, {field: value}):
                with self.assertRaises(release.PlanError):
                    release.run(self.plan, REPO, True)
        self.assertEqual(self.hub.writes, [])

    def test_bad_plans(self):
        for field, value in [
                ("paths", ["../test.py"]), ("paths", ["/test.py"]), ("paths", [".git/config"]),
                ("paths", ["src/*.py"]), ("paths", ["foo", "FOO"]), ("paths", []),
                ("id", "blank-names"), ("id", "a-->"), ("team", "unknown"),
                ("depends_on", ["missing"]), ("depends_on", ["walkthrough"]),
                ("depends_on", ["blank-names", "blank-names"]), ("depends_on", "x"),
                ("acceptance", []), ("acceptance", ["## Dependencies"]),
                ("acceptance", ["\n", "a"]), ("outcome", "<!-- forged -->"), ("title", " "),
                ("rollback", "do this\n## Outcome"), ("extra_field", True)]:
            with self.subTest(field=field, value=value):
                bad = deepcopy(self.plan)
                bad["items"][1][field] = value
                with self.assertRaises(release.PlanError):
                    release.run(bad, REPO, True)
        for capacity in (-1, True, 0, "1"):
            self.plan["teams"]["team-a"] = capacity
            with self.assertRaises(release.PlanError):
                release.run(self.plan, REPO, True)
        self.api.assert_not_called()

    def test_back_reference_and_explicit_cycle(self):
        first, second, third = self.plan["items"]
        second["depends_on"] = [third["id"]]
        self.assertEqual([i["id"] for i in release.schedule(self.plan)],
                         ["blank-names", "staging-check", "walkthrough"])
        first["depends_on"] = [second["id"]]
        with self.assertRaisesRegex(release.PlanError, "cycle"):
            release.run(self.plan, REPO, True)
        self.api.assert_not_called()

    def test_duplicate_json_fields(self):
        with self.assertRaisesRegex(release.PlanError, "duplicate JSON"):
            json.loads('{"teams":{"one":1,"one":2}}', object_pairs_hook=release.unique_fields)

    def test_too_many_dependencies_before_post(self):
        sample = self.plan["items"][0]
        tasks = [dict(sample, id=f"step-{i}", paths=[f"{i}.py"]) for i in range(11)]
        self.plan["items"] = tasks + [dict(sample, depends_on=[item["id"] for item in tasks])]
        with self.assertRaisesRegex(release.PlanError, "10 dependencies"):
            release.run(self.plan, REPO, True)
        self.assertEqual(self.hub.writes, [])

    def test_oversize_body_rejected_before_post(self):
        self.plan["items"][-1]["acceptance"] = [str(k) * 1900 for k in range(7)]
        with self.assertRaisesRegex(release.PlanError, "too long"):
            release.run(self.plan, REPO, True)
        self.assertEqual(self.hub.writes, [])

    def test_capacity_deferral_has_no_dependency(self):
        self.plan["items"][1]["team"] = "team-a"
        result = release.schedule(self.plan)
        self.assertEqual([r["wave"] for r in result], [1, 2, 3])
        self.assertEqual(result[1]["requires"], [])

    def test_file_replaced_by_directory_tracks_each_distinct_prior_writer(self):
        sample = self.plan["items"][0]
        self.plan["teams"] = {"team-a": 4}
        self.plan["items"] = [
            dict(sample, id=key, paths=[path], depends_on=[])
            for key, path in (("templates", "app/src/notify/templates.py"),
                              ("usage", "app/src/NOTIFY/usage.py"),
                              ("hotfix", "app/src/notify"),
                              ("other", "app/src/notify_helpers.py"))]
        result = release.schedule(self.plan)
        self.assertEqual([r["wave"] for r in result], [1, 1, 1, 2])
        self.assertEqual(result[-1]["id"], "hotfix")
        self.assertCountEqual(result[-1]["requires"], ["templates", "usage"])
        self.plan["items"].reverse()
        result = release.schedule(self.plan)
        self.assertEqual([r["wave"] for r in result], [1, 1, 2, 2])
        self.assertEqual([r["requires"] for r in result], [[], [], ["hotfix"], ["hotfix"]])
        self.api.assert_not_called()

    def test_randomized_wave_invariants(self):
        rng = random.Random(2026)
        self.plan["teams"]["team-b"] = 3
        sample = self.plan["items"][0]
        for _ in range(40):
            items = []
            for k in range(30):
                items.append(dict(sample, id=f"task-{k}", team=rng.choice(["team-a", "team-b"]),
                                  paths=[f"file{rng.randrange(6)}.py"],
                                  depends_on=[item["id"] for item in items if rng.random() < 0.1]))
            rng.shuffle(items)
            self.plan["items"] = items
            scheduled = release.schedule(self.plan)
            self.assertEqual(len(scheduled), 30)
            waves, prior, per_wave = {}, {}, {}
            for item in scheduled:
                key, wave = item["id"], item["wave"]
                self.assertNotIn(key, waves)
                waves[key] = wave
                for dep in item["requires"]:
                    self.assertLess(waves[dep], wave)
                self.assertTrue(set(item["depends_on"]).issubset(item["requires"]))
                for path in item["paths"]:
                    if path in prior:
                        self.assertIn(prior[path], item["requires"])
                    prior[path] = key
                slot = (item["team"], wave)
                per_wave[slot] = per_wave.get(slot, 0) + 1
                self.assertLessEqual(per_wave[slot], self.plan["teams"][item["team"]])


class TransportTests(unittest.TestCase):
    @patch("tools.release.subprocess.run")
    def test_conflicting_issue_numbers_are_not_accepted(self, launch):
        launch.return_value.returncode = 0
        launch.return_value.stdout = '{"number": 11, "number": 12}'
        with self.assertRaisesRegex(release.PlanError, "duplicate JSON field"):
            release.api("repos/acme/project/issues", {"title": "Issue"})
        launch.assert_called_once()

    @patch("tools.release.subprocess.run")
    def test_payload_uses_stdin_and_gh_without_shell(self, launch):
        launch.return_value.stdout = '{"number": 12}'
        launch.return_value.returncode = 0
        payload = {"title": "quotes and $() and ;", "body": "a\nb"}
        route = "repos/acme/project/issues"
        self.assertEqual(release.api(route, payload), {"number": 12})
        self.assertEqual(launch.call_args.args[0],
                         ["gh", "api", "--hostname", "github.com", "--method", "POST",
                          route, "--input", "-"])
        self.assertEqual(json.loads(launch.call_args.kwargs["input"]), payload)
        self.assertFalse(launch.call_args.kwargs.get("shell"))
        launch.return_value.returncode = 1
        with self.assertRaisesRegex(release.PlanError, "GitHub request failed"):
            release.api(route)


if __name__ == "__main__":
    unittest.main()
