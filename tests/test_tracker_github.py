"""No network calls. Test the dry reader with small GitHub REST/GraphQL fixtures."""

import json
import subprocess
import unittest
from unittest.mock import patch

from tools import tracker_github as g

REPO = "example/greeter"
HEAD = "a" * 40
OLDER = "b" * 40
THIRD = "c" * 40
TIME = "2026-02-01T09:00:00Z"
LATER = "2026-02-02T09:00:00Z"


def tip(branch="main"):
    data = dict(committer={"date": TIME}, message="First line\nprivate body")
    return dict(name=branch, commit=dict(sha=HEAD, commit=data))


def push(event_id, sha, branch="main"):
    return dict(type="PushEvent", id=str(event_id), created_at=LATER, repo=dict(name=REPO),
                payload=dict(ref="refs/heads/" + branch, head=sha))


def pull(**kwargs):
    row = dict(number=7, merged=False, state="open", title="Short title",
               merge_commit_sha=OLDER, updated_at=TIME,
               base=dict(repo=dict(full_name=REPO), ref="main"),
               head=dict(repo=dict(full_name=REPO), ref="feature/x", sha=HEAD))
    return {**row, **kwargs}


def action(ident=10, **kwargs):
    row = dict(id=ident, name="Build", workflow_id=5, event="push", head_sha=HEAD,
               status="completed", conclusion="success", run_attempt=1,
               head_branch="main", check_suite_id=1000 + ident,
               created_at=TIME, updated_at=LATER, repository=dict(full_name=REPO))
    return {**row, **kwargs}


def check(ident=20, **kwargs):
    row = dict(id=ident, name="Build", head_sha=HEAD, app=dict(id=44, slug="external"),
               status="completed", conclusion="success", started_at=TIME, completed_at=LATER,
               check_suite=dict(id=1010))
    return {**row, **kwargs}


def deployment(ident=11, name="staging", **kwargs):
    return {**dict(id=ident, sha=HEAD, created_at=TIME, environment=name, task="deploy",
                   production_environment=False, transient_environment=False), **kwargs}


def status(ident=9, state="success", deploy_id=11, **kwargs):
    path = f"https://api.github.com/repos/{REPO}/deployments/{deploy_id}"
    return {**dict(id=ident, deployment_url=path, state=state, created_at=LATER), **kwargs}


def runs(*items):
    return dict(total_count=len(items), workflow_runs=list(items))


def checks(*items):
    return dict(total_count=len(items), check_runs=list(items))


def legacy(ident, **kwargs):
    return {**dict(id=ident, context="Build", state="success", created_at=TIME, updated_at=LATER,
                   url=f"https://api.github.com/repos/{REPO}/statuses/{HEAD}"), **kwargs}


def statuses(*items):
    return dict(sha=HEAD, total_count=len(items), statuses=list(items))


class TrackerGitHubTests(unittest.TestCase):
    def setUp(self):
        mocked = patch.object(g, "_api")
        self.api = mocked.start()
        self.addCleanup(mocked.stop)

    def inspect(self, *responses, legacy_page=None):
        self.api.side_effect = [*responses, statuses() if legacy_page is None else legacy_page]
        return g.inspect_sha(REPO, HEAD)

    def test_invalid_arguments_rejected_before_network(self):
        for repo in ["https://github.com/a/b", "owner/..", "owner/../x", "name/repo?p=1", "x/y\n"]:
            with self.subTest(repo=repo), self.assertRaises(ValueError):
                g.inspect_sha(repo, HEAD)
        for sha in [None, "main", "0" * 40, HEAD + "?x=1", HEAD[:8]]:
            with self.subTest(sha=sha), self.assertRaises(ValueError):
                g.commit(REPO, sha)
        for branch in ["", "-x", "main?ref=foo", "../dev", "main\n", "topic\\a", "spec//x"]:
            with self.subTest(branch=branch), self.assertRaises(ValueError):
                g.pushes(REPO, branch, 1)
        for limit in [0, -1, 301, True]:
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                g.pushes(REPO, "main", limit)
        with self.assertRaises(ValueError):
            g.pr(REPO, "5/evil")
        self.api.assert_not_called()

    def test_tip_fallback_and_slash_branch(self):
        self.api.side_effect = [[], tip("feature/a")]
        self.assertEqual(g.pushes(REPO, "feature/a", 2), [
            dict(sha=HEAD, time=TIME, branch="feature/a", subject="First line", event_id=None)])
        self.assertIn("feature%2Fa", self.api.call_args.args[0])

    def test_distinct_push_ids_preserve_repeated_sha_and_dedup_feed(self):
        feed = [push(7, HEAD), push(7, HEAD), push(6, THIRD, "dev"), push(5, "0" * 40),
                push(4, OLDER), push(3, HEAD), push(2, THIRD)]
        headline = {"data": {"repository": {"c0": dict(oid=OLDER, messageHeadline="Prior update")}}}
        self.api.side_effect = [feed, tip(), headline]
        items = g.pushes(REPO, "main", 3)
        self.assertEqual([r["event_id"] for r in items], ["7", "4", "3"])
        self.assertEqual([r["sha"] for r in items], [HEAD, OLDER, HEAD])
        self.assertEqual(items[0]["time"], LATER)
        self.assertEqual(items[1]["subject"], "Prior update")
        payload = self.api.call_args.args[1]
        self.assertTrue(payload["query"].startswith("query Headlines("))
        self.assertEqual(payload["variables"]["v0"], OLDER)

    def test_delayed_activity_feed_never_hides_head(self):
        self.api.side_effect = [[push(4, OLDER)], tip(), RuntimeError("optional headline unavailable")]
        rows = g.pushes(REPO, "main", 2)
        self.assertEqual([r["sha"] for r in rows], [HEAD, OLDER])
        self.assertEqual(rows[1]["subject"], "Push " + OLDER[:12])

    def test_exact_commit_and_branch_identity(self):
        obj = tip()["commit"]
        self.api.return_value = {"sha": obj["sha"], **obj["commit"]}
        self.assertEqual(g.commit(REPO, HEAD.upper()), {
            "sha": HEAD, "time": TIME, "subject": "First line", "branch": ""})
        with self.assertRaises(RuntimeError):
            g.commit(REPO, THIRD)
        self.api.side_effect = [[], tip("dev")]
        with self.assertRaises(RuntimeError):
            g.pushes(REPO, "main", 1)

    def test_pr_ignores_preview_merge_sha(self):
        for state in ["open", "closed"]:
            self.api.return_value = pull(state=state)
            row = g.pr(REPO, 7)
            self.assertIsNone(row["merge_sha"])
            self.assertEqual(row["closed"], state == "closed")
        self.api.return_value = pull(merged=True, state="closed", merged_at=LATER)
        self.assertEqual(g.pr(REPO, 7), dict(
            head=HEAD, branch="feature/x", merged=True, merge_sha=OLDER, closed=True,
            subject="Short title", time=LATER, base="main"))
        self.api.return_value = pull(merged=True, state="closed", merged_at=LATER, merge_commit_sha=None)
        with self.assertRaises(RuntimeError):
            g.pr(REPO, 7)

    def test_associated_only_exact_head_and_repo(self):
        self.api.return_value = [
            pull(number=1, head=dict(sha=HEAD, repo=None)),
            pull(number=2, head=dict(sha=OLDER, repo=dict(full_name=REPO))),
            pull(number=3, head=dict(sha=HEAD, repo=dict(full_name="fork/greeter"))),
            pull(number=4, base=dict(repo=dict(full_name="other/greeter"))),
            pull(), pull(),
        ]
        self.assertEqual(g.associated(REPO, HEAD), [7])
        self.api.return_value = [pull(), pull(merged=True, state="closed")]
        with self.assertRaises(RuntimeError):
            g.associated(REPO, HEAD)

    def test_latest_workflow_attempt_and_distinct_triggers(self):
        result = self.inspect(runs(
            action(10, run_attempt=2, conclusion="failure"), action(10, run_attempt=1),
            action(9, run_attempt=3), action(11, event="pull_request"),
            action(12, workflow_id=77, status="queued", conclusion="success")),
            checks(check(), check(30, app=dict(id=1, slug="github-actions"))), [])
        self.assertEqual(result["errors"], [])
        self.assertEqual({r["key"]: r["state"] for r in result["runs"]}, {
            "workflow:5:push:main": "failure", "workflow:5:pull_request:main": "success",
            "workflow:77:push:main": "pending", "check:44:1010:Build": "success"})
        self.assertEqual(result["runs"][0]["attempt"], 2)
        self.assertEqual(result["runs"][0]["created"], TIME)
        self.assertTrue(all(r["url"].startswith("https://github.com/") for r in result["runs"]))

    def test_scheduled_excluded_and_branch_preserved(self):
        actions = runs(
            action(10, head_branch="main", conclusion="failure"),
            action(11, head_branch="release/1"),
            action(12, event="schedule", conclusion="failure"),
        )
        jobs = checks(check(19, app=dict(id=1, slug="github-actions"),
                            check_suite=dict(id=1012), conclusion="failure"))
        info = self.inspect(actions, jobs, [])
        self.assertEqual(info["errors"], [])
        self.assertEqual({r["branch"]: r["state"] for r in info["runs"]},
                         {"main": "failure", "release/1": "success"})

    def test_orphan_actions_failures_and_conflicting_job_retained(self):
        def job(ident, suite):
            return check(ident, app=dict(id=1, slug="github-actions"),
                         check_suite=dict(id=suite), conclusion="failure")

        info = self.inspect(runs(action(10), action(11)),
                            checks(job(21, 999), job(22, 1010), job(23, 1011)), [])
        self.assertEqual(info["errors"], [])
        self.assertEqual({r["key"]: r["state"] for r in info["runs"]}, {
            "workflow:5:push:main": "success",
            "orphan:999:Build": "failure", "job:1011:Build": "failure",
        })
        info = self.inspect(RuntimeError("private"), checks(job(5, 456)), [])
        self.assertTrue(info["errors"])
        self.assertEqual(info["runs"][0]["state"], "failure")

    def test_legacy_status_latest_id_and_distinct_namespace(self):
        page = statuses(legacy(32, context="BUILD", state="error"), legacy(31),
                        legacy(33, context="External", state="pending"))
        info = self.inspect(runs(action()), checks(check()), [], legacy_page=page)
        self.assertEqual(info["errors"], [])
        self.assertEqual({r["key"]: r["state"] for r in info["runs"]}, {
            "workflow:5:push:main": "success", "check:44:1010:Build": "success",
            "status:build": "failure", "status:external": "pending"})
        self.assertIn(f"commits/{HEAD}/status?", self.api.call_args.args[0])

    def test_legacy_status_errors_cannot_be_green(self):
        for page in [
            {**statuses(legacy(1)), "sha": OLDER}, statuses(legacy(1, url="https://other.example")),
            {**statuses(), "total_count": 1}, statuses(legacy(1, updated_at=TIME, created_at=LATER)),
            RuntimeError("PRIVATE"),
        ]:
            with self.subTest(page=page):
                info = self.inspect(runs(), checks(), [deployment()], [status()], legacy_page=page)
                self.assertTrue(info["errors"])
                self.assertNotIn("PRIVATE", json.dumps(info))

    def test_duplicate_evidence_in_one_page_is_incomplete(self):
        for observations in (
            (runs(action(), action(conclusion="failure")), checks(), []),
            (runs(), checks(check(), check(conclusion="failure")), []),
            (runs(), checks(), [deployment(), deployment(task="restart")]),
            (runs(), checks(), [deployment()], [status(), status(state="failure")]),
        ):
            with self.subTest(inputs=observations):
                self.assertTrue(self.inspect(*observations)["errors"])

    def test_inverted_workflow_or_check_clock_is_incomplete(self):
        for workflows, jobs in [(runs(action(created_at=LATER, updated_at=TIME)), checks()),
                                (runs(), checks(check(started_at=LATER, completed_at=TIME)))]:
            self.assertTrue(self.inspect(workflows, jobs, [])["errors"])

    def test_same_check_name_in_two_external_suites_cannot_hide_failure(self):
        first = check(10, check_suite=dict(id=600), conclusion="failure")
        second = check(11, check_suite=dict(id=601))
        result = self.inspect(runs(), checks(first, second), [])
        self.assertEqual({r["state"] for r in result["runs"]}, {"failure", "success"})

    def test_normalized_states(self):
        for raw, expected in [
            ("action_required", "waiting"), ("timed_out", "failure"), ("cancelled", "cancelled"),
            ("skipped", "skipped"), ("neutral", "skipped"), ("future-value", "unknown")]:
            self.assertEqual(g._run_state(action(conclusion=raw)), expected)
        self.assertEqual(g._run_state(action(status="in_progress")), "running")
        self.assertEqual(g._run_state(action(status="success", conclusion="failure")), "unknown")
        result = self.inspect(runs(action(conclusion=None)), checks(), [])
        self.assertEqual(result["runs"][0]["state"], "unknown")
        self.assertTrue(result["errors"])

    def test_latest_deployment_identity_before_inactivity_time(self):
        display_link = f"https://github.com/{REPO}/actions/runs/4/job/5"
        result = self.inspect(runs(), checks(), [
            deployment(11), deployment(7, "Staging", updated_at=LATER), deployment(14, "prod")],
            [status(8, "failure"), status(9, "success", log_url=display_link)],
            [status(10, "inactive", 14, log_url="https://github.com@evil.example/private")])
        self.assertEqual(result["errors"], [])
        self.assertEqual([d["id"] for d in result["deployments"]], [11, 14])
        self.assertEqual([d["state"] for d in result["deployments"]], ["success", "inactive"])
        self.assertEqual([d["url"] for d in result["deployments"]], [display_link, ""])
        self.assertEqual(self.api.call_count, 6)
        self.assertFalse(any("/deployments/7/" in c.args[0] for c in self.api.call_args_list))

    def test_skips_custom_tasks_and_transient_previews(self):
        for overrides in [
            dict(task="destroy"), dict(task="restart"), dict(task="preview"),
            dict(task="custom"), dict(transient_environment=True),
        ]:
            with self.subTest(overrides=overrides):
                info = self.inspect(runs(), checks(), [deployment(10), deployment(**overrides)])
                self.assertEqual(info["errors"], [])
                self.assertEqual(info["deployments"][0]["state"], "skipped")
                self.assertFalse(any("/statuses?" in c.args[0] for c in self.api.call_args_list))

    def test_production_flag_is_explicit_and_missing_metadata_fails_closed(self):
        for flag in [True, False, None]:
            info = self.inspect(runs(), checks(),
                                [deployment(name="production", production_environment=flag)], [status()])
            row = info["deployments"][0]
            self.assertEqual(row["state"], "success")
            self.assertIs(row["production"], flag)
            self.assertEqual(row["task"], "deploy")
            self.assertIs(row["transient"], False)
        for key in ["task", "transient_environment"]:
            partial = deployment()
            del partial[key]
            info = self.inspect(runs(), checks(), [partial])
            self.assertTrue(info["errors"])
            self.assertFalse(any(r["state"] == "success" for r in info["deployments"]))

    def test_pre_creation_status_is_rejected(self):
        info = self.inspect(runs(), checks(), [deployment(created_at=LATER)], [status(created_at=TIME)])
        self.assertTrue(info["errors"])
        self.assertEqual(info["deployments"][0]["state"], "unknown")

    def test_unreported_deployment_stays_pending(self):
        result = self.inspect(runs(), checks(), [deployment()], [])
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["deployments"][0]["state"], "pending")

    def test_mismatched_sha_and_deployment_status_fail_closed(self):
        result = self.inspect(runs(action(head_sha=OLDER)), checks(check(head_sha=THIRD)),
                              [deployment(11, sha=OLDER)])
        self.assertEqual(len(result["errors"]), 3)
        self.assertEqual(result["deployments"], [])
        self.assertEqual(result["runs"], [])
        for other in (status(deploy_id=24), status(environment="production")):
            result = self.inspect(runs(), checks(), [deployment()], [other])
            self.assertTrue(result["errors"])
            self.assertEqual(result["deployments"][0]["state"], "unknown")

    def test_endpoint_errors_redacted_and_valid_sources_retained(self):
        private = "sensitive log"
        result = self.inspect(runs(action()), RuntimeError(private), [deployment()], RuntimeError(private))
        self.assertEqual(len(result["errors"]), 2)
        self.assertEqual(result["runs"][0]["state"], "success")
        self.assertEqual(result["deployments"][0]["state"], "unknown")
        self.assertNotIn(private, json.dumps(result))

    def test_page_budget_and_truncated_response(self):
        rows = [action(i + 1) for i in range(101)]
        result = self.inspect(dict(total_count=101, workflow_runs=rows[:100]),
                              dict(total_count=101, workflow_runs=rows[100:]), checks(), [])
        self.assertFalse(result["errors"])
        self.assertEqual(result["runs"][0]["id"], 101)
        short = dict(total_count=101, workflow_runs=[action()])
        result = self.inspect(short, checks(), [deployment(i + 1, f"env{i}") for i in range(13)])
        self.assertEqual(len(result["errors"]), 2)
        self.assertFalse(result["deployments"])
        self.api.reset_mock()
        full = [dict(total_count=301, workflow_runs=[action(i + 1) for i in range(k, k + 100)])
                for k in (0, 100, 200)]
        result = self.inspect(*full, checks(), [])
        self.assertTrue(result["errors"])
        self.assertEqual(self.api.call_count, 6)

    def test_duplicate_page_can_hide_failure_and_is_incomplete(self):
        first = dict(total_count=101, workflow_runs=[action(i + 1) for i in range(100)])
        again = dict(total_count=101, workflow_runs=[action(100)])
        result = self.inspect(first, again, checks(), [])
        self.assertFalse(result["runs"])
        self.assertTrue(result["errors"])


class TransportTests(unittest.TestCase):
    @patch("tools.tracker_github.subprocess.run")
    def test_explicit_access_denial_names_only_the_affected_read(self, run):
        def ok(data):
            return subprocess.CompletedProcess([], 0, json.dumps(data))

        for value, reason in [(403, "Resource not accessible by integration"),
                              ("403", "Resource not accessible by personal access token")]:
            denied = subprocess.CompletedProcess([], 1, json.dumps(
                dict(status=value, message=reason, documentation_url="PRIVATE")), "PRIVATE")
            for index, permission in enumerate(("Actions", "Checks", "Deployments", "Commit statuses")):
                results = [ok(runs(action())), ok(checks()), ok([]), ok(statuses())]
                results[index] = denied
                run.side_effect = results
                with self.subTest(permission=permission, reason=reason):
                    info = g.inspect_sha(REPO, HEAD)
                    self.assertEqual(info["errors"], [
                        f"GitHub denied access (403). Check {permission} read access for this repository."])
                    self.assertNotIn("PRIVATE", json.dumps(info))
                    if index != 0:
                        self.assertEqual(info["runs"][0]["state"], "success")
            run.side_effect = [ok(runs()), ok(checks()), ok([deployment(), deployment(12, "prod")]),
                               denied, denied, ok(statuses())]
            info = g.inspect_sha(REPO, HEAD)
            self.assertEqual([d["state"] for d in info["deployments"]], ["unknown", "unknown"])
            self.assertEqual(len(info["errors"]), 1)
            self.assertIn("Deployments read access", info["errors"][0])

    @patch("tools.tracker_github.subprocess.run")
    def test_rate_limits_and_other_failures_do_not_suggest_more_permissions(self, run):
        for code, message in [(403, "API rate limit exceeded for PRIVATE"),
                              (403, "You have exceeded a secondary rate limit."),
                              (404, "Resource not accessible by integration"), (500, "PRIVATE")]:
            response = subprocess.CompletedProcess([], 1, json.dumps(dict(status=code, message=message)))
            run.side_effect = [response] * 4
            info = g.inspect_sha(REPO, HEAD)
            self.assertEqual(len(info["errors"]), 4)
            self.assertNotIn("read access", json.dumps(info))
            self.assertNotIn("PRIVATE", json.dumps(info))

    @patch("tools.tracker_github.subprocess.run")
    def test_conflicting_statuses_make_the_read_unavailable(self, run):
        raw = '[{"state":"failure","state":"success"}]'
        run.return_value = subprocess.CompletedProcess([], 0, raw)
        with self.assertRaisesRegex(RuntimeError, "GitHub read failed"):
            g._api("repos/example/greeter/deployments/1/statuses")

    @patch("tools.tracker_github.subprocess.run")
    def test_cli_get_and_redacted_failures(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, "[]")
        g.associated(REPO, HEAD)
        args = run.call_args.args[0]
        self.assertEqual(args[:-1], ["gh", "api", "--hostname", "github.com", "--method", "GET"])
        self.assertTrue(args[-1].startswith(f"repos/{REPO}/commits/{HEAD}/pulls?"))
        self.assertNotIn("shell", run.call_args.kwargs)
        for failure in [FileNotFoundError("private"), subprocess.TimeoutExpired("private", 30),
                        subprocess.CompletedProcess([], 1, "private"),
                        subprocess.CompletedProcess([], 0, "private")]:
            with self.subTest(failure=failure), self.assertRaises(RuntimeError) as caught:
                run.side_effect = [failure]
                g.pr(REPO, 7)
            self.assertNotIn("private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
