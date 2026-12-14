"""Synthetic lifecycles prove correlation and intentionally exercise missing evidence."""
from contextlib import redirect_stdout
from io import StringIO
import base64
import fcntl
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from tools import pipeline as p

REPO = "example/checkout"
HEAD, MERGE, OTHER = ("1" * 40, "2" * 40, "3" * 40)


def when(minute):
    return f"2026-01-01T10:{minute:02}:00Z"


def head(sha=HEAD, branch="fix", event="123", minute=1):
    return dict(sha=sha, branch=branch, time=when(minute), event_id=event, subject="Fix CSV header")


def row(state="success", name="production", minute=15, ident=1, **extra):
    return dict(state=state, name=name, time=when(minute), id=ident, url="", **extra)


def pr(sha=HEAD, merged=True, release=MERGE):
    return dict(head=sha, subject="Fix CSV", branch="fix", base="main", closed=merged, merged=merged,
                merge_sha=release if merged else None, time=when(10))


class Source:
    def __init__(self):
        self.events = [head()]
        self.lineage = []
        self.review = pr()
        self.data = {HEAD: p.empty(), MERGE: p.empty(), OTHER: p.empty()}

    def pushes(self, repo, branch, limit):
        return [h for h in self.events if h["branch"] == branch][:limit]

    def pr(self, repo, number):
        return self.review

    def commit(self, repo, sha):
        return head(sha, "", None)

    def associated(self, repo, sha):
        return self.lineage

    def inspect_sha(self, repo, sha):
        return self.data[sha]


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.src = Source()
        self.snap = p.blank(REPO, "production", "github")
        self.start, self.end = self.src.data[HEAD], self.src.data[MERGE]

    def poll(self, **selectors):
        selectors = selectors or dict(branches=["fix"])
        self.snap = p.observe(self.snap, self.src, at=when(50), **selectors)
        return self.snap["changes"][0]

    def test_demo_is_current_and_uses_real_reducer(self):
        snap = p.demo()
        self.assertEqual([v["status"] for v in snap["changes"]],
                         ["Failed", "Waiting", "Running", "Deployed", "No evidence", "Superseded"])
        attempts = [event for row in snap["changes"] for event in row["evidence"]["deployments"]]
        self.assertEqual(len(attempts), len({event["id"] for event in attempts}))
        self.assertEqual((p.ROOT / "examples/pipeline/demo.html").read_text(), p.render(snap))

    def test_demo_single_change_and_empty_poll_need_no_pool(self):
        with patch.object(p, "ThreadPoolExecutor", side_effect=AssertionError("Unexpected pool")):
            self.assertEqual(len(p.demo()["changes"]), 6)
            self.assertEqual(p.observe(self.snap, self.src, at=when(50))["changes"], [])
            self.assertEqual(self.poll()["sha"], HEAD)

    def test_serial_poll_keeps_push_windows_and_read_sharing(self):
        self.src.events = [head(event="later", minute=20), head(event="first", minute=2),
                           head(OTHER, event="other", minute=1)]
        self.start["deployments"] = [row(minute=25, created=when(18))]
        with patch.object(p, "ThreadPoolExecutor", side_effect=AssertionError("Unexpected pool")), \
                patch.object(self.src, "inspect_sha", wraps=self.src.inspect_sha) as inspect:
            self.poll(branches=["fix"], workers=1)
            self.assertEqual(inspect.call_count, 2)
            self.assertEqual([(r["event_id"], r["status"]) for r in self.snap["changes"]],
                             [("later", "No evidence"), ("first", "Deployed"), ("other", "No evidence")])

    def test_green_ci_and_staging_are_not_production(self):
        self.assertEqual(self.poll()["status"], "No evidence")
        self.start["runs"].append(row(name="Tests"))
        self.assertEqual(self.poll()["status"], "Awaiting target")
        self.start["deployments"].append(row(name="staging"))
        self.assertEqual(self.poll()["status"], "Awaiting target")

    def test_target_state_changes(self):
        for raw, label in [("pending", "Running"), ("waiting", "Waiting"), ("cancelled", "Cancelled"),
                           ("failure", "Failed"), ("unknown", "Incomplete"), ("skipped", "Awaiting target"),
                           ("success", "Deployed"), ("inactive", "Inactive")]:
            self.start["deployments"] = [row(raw, name="Production")]
            self.assertEqual(self.poll()["status"], label)

    def test_outage_never_masks_missing_evidence(self):
        self.start["deployments"] = [row()]
        self.assertEqual(self.poll()["status"], "Deployed")
        def pushes(*_):
            raise RuntimeError("secret failure text")
        self.src.pushes = pushes
        self.assertEqual(self.poll()["status"], "Incomplete")
        self.assertTrue(self.snap["errors"])
        self.assertNotIn("secret", json.dumps(self.snap))

    def test_different_workstream_survives_one_failure(self):
        self.src.events.append(head(OTHER, event="other"))
        def check(repo, rev):
            if rev == HEAD:
                raise TimeoutError("redacted")
            return dict(p.empty(), deployments=[row()])
        self.src.inspect_sha = check
        self.poll()
        self.assertEqual([x["status"] for x in self.snap["changes"]], ["Incomplete", "Deployed"])

    def test_multiple_workers_really_overlap(self):
        self.src.events.append(head(OTHER, event="other"))
        barrier = threading.Barrier(2, timeout=10)
        def check(repo, rev):
            barrier.wait()
            return p.empty()
        self.src.inspect_sha = check
        self.poll(branches=["fix"], workers=2)
        self.assertEqual(len(self.snap["changes"]), 2)

    def test_overlapping_selectors_share_only_current_round_reads(self):
        self.src.lineage = [12]
        self.end["deployments"] = [row()]
        selectors = dict(branches=["fix"], shas=[HEAD], prs=[12], workers=3)
        with patch.object(self.src, "inspect_sha", wraps=self.src.inspect_sha) as inspected, \
                patch.object(self.src, "associated", wraps=self.src.associated) as linked, \
                patch.object(self.src, "pr", wraps=self.src.pr) as fetched:
            self.poll(**selectors)
            self.assertEqual(len({r["key"] for r in self.snap["changes"]}), 3)
            self.assertEqual({r["status"] for r in self.snap["changes"]}, {"Deployed"})
            self.assertEqual((inspected.call_count, linked.call_count, fetched.call_count), (2, 1, 1))
            self.end["deployments"] = [row("failure")]
            self.poll(**selectors)
            self.assertEqual({r["status"] for r in self.snap["changes"]}, {"Failed"})
            self.assertEqual((inspected.call_count, fetched.call_count), (4, 2))

    def test_independent_push_windows_share_reads_without_starving_other_revision(self):
        self.src.events = [head(event="second", minute=20), head(event="first", minute=2),
                           head(OTHER, event="other", minute=1)]
        calls = []
        barrier = threading.Barrier(2, timeout=5)
        def inspect(repo, sha):
            calls.append(sha)
            barrier.wait()
            if sha == OTHER:
                return p.empty()
            return dict(p.empty(), deployments=[row(minute=25, created=when(18))])
        self.src.inspect_sha = inspect
        self.poll(branches=["fix"], workers=2)
        self.assertCountEqual(calls, [HEAD, OTHER])
        self.assertEqual({r["event_id"]: r["status"] for r in self.snap["changes"]},
                         {"first": "Deployed", "second": "No evidence", "other": "No evidence"})

    def test_read_error_shared_for_one_poll_then_retried_once(self):
        with patch.object(self.src, "inspect_sha", side_effect=[TimeoutError("PRIVATE"),
                          dict(p.empty(), deployments=[row()])]) as reads:
            self.poll(branches=["fix"], shas=[HEAD])
            self.assertEqual(reads.call_count, 1)
            self.assertEqual([r["status"] for r in self.snap["changes"]], ["Incomplete"] * 2)
            self.assertNotIn("PRIVATE", json.dumps(self.snap))
            self.poll(branches=["fix"], shas=[HEAD])
            self.assertEqual(reads.call_count, 2)
            self.assertEqual([r["status"] for r in self.snap["changes"]], ["Deployed"] * 2)

    def test_automatic_pr_lookup_is_shared_across_multiple_pushes(self):
        self.src.events = [head(event="y", minute=4), head(event="x", minute=3)]
        self.src.lineage = [3]
        with patch.object(self.src, "pr", wraps=self.src.pr) as fetched:
            self.poll()
            fetched.assert_called_once_with(REPO, 3)

    def test_merged_pr_uses_exact_new_revision(self):
        self.start["deployments"] = [row()]
        self.src.review = pr(merged=False)
        first = self.poll(prs=[12])
        self.assertEqual(first["status"], "In review")
        self.src.review = pr()
        second = self.poll(prs=[12])
        self.assertEqual(second["release"], MERGE)
        self.assertEqual(second["status"], "No evidence")
        self.assertEqual(second["source"]["deployments"], [row()])
        self.end["deployments"] = [row()]
        third = self.poll(prs=[12])
        self.assertEqual(third["status"], "Deployed")
        self.assertEqual([r["status"] for r in third["history"]], ["In review", "No evidence", "Deployed"])

    def test_merged_pr_cannot_inherit_past_deployment(self):
        self.end["deployments"] = [row(created=when(9))]
        self.assertEqual(self.poll(prs=[12])["status"], "No evidence")

    def test_fast_forward_tracks_checks_on_base(self):
        self.src.review = pr(release=HEAD)
        self.start["deployments"] = [row()]
        self.start["runs"] = [row("failure", name="merge", branch="main")]
        self.assertEqual(self.poll(prs=[12])["status"], "Failed")

    def test_previous_pr_head_cannot_collect_new_release(self):
        self.src.review = pr(merged=False)
        old = self.poll(prs=[12])
        self.src.review = pr(sha=OTHER)
        self.end["deployments"] = [row()]
        self.poll(prs=[12])
        revisions = {v["sha"]: v for v in self.snap["changes"]}
        self.assertEqual(revisions[HEAD]["status"], "Superseded")
        self.assertEqual(revisions[HEAD]["key"], old["key"])
        self.assertEqual(revisions[OTHER]["status"], "Deployed")

    def test_failed_pr_lookup_is_incomplete(self):
        self.poll(prs=[8])
        def pr(*_):
            raise OSError()
        self.src.pr = pr
        self.assertEqual(self.poll(prs=[8])["status"], "Incomplete")

    def test_ambiguous_pr_is_incomplete(self):
        self.src.lineage = [1, 2]
        self.start["deployments"] = [row()]
        self.assertEqual(self.poll()["status"], "Incomplete")

    def test_unmerged_closed_pr(self):
        self.src.lineage = [9]
        self.src.review = dict(pr(merged=False), closed=True)
        self.start["deployments"] = [row()]
        self.assertEqual(self.poll()["status"], "Closed")

    def test_incomplete_head_for_merged_pr(self):
        self.start["errors"] = ["Missing CI"]
        self.end["deployments"] = [row()]
        self.assertEqual(self.poll(prs=[8])["status"], "Incomplete")

    def test_reused_sha_has_distinct_push_keys(self):
        self.src.events = [head(event="2", minute=20), head(event="1", minute=2)]
        self.start["deployments"] = [row(minute=25, created=when(15))]
        first = self.poll()
        self.assertEqual(first["status"], "No evidence")
        self.assertEqual(self.snap["changes"][1]["status"], "Deployed")
        self.assertNotEqual(first["key"], self.snap["changes"][1]["key"])
        self.start["deployments"] = [row(minute=30)]
        self.assertEqual(self.poll()["status"], "Deployed")
        self.assertEqual(self.snap["changes"][1]["status"], "No evidence")

    def test_push_collision_fails_closed(self):
        self.src.events = [head(event="1"), head(event="2")]
        self.start["deployments"] = [row()]
        self.assertEqual(self.poll()["status"], "Incomplete")

    def test_lagged_push_reconciles_to_same_tab(self):
        self.src.events = [head(event=None)]
        key = self.poll()["key"]
        self.src.events = [head(event="100")]
        self.assertEqual(self.poll()["key"], key)
        self.src.events = [head(event=None)]
        self.assertEqual(self.poll()["key"], key)
        self.assertEqual(len(self.snap["changes"]), 1)

    def test_rollback_and_manual_selections_are_pinned(self):
        self.src.events = [head(minute=1), head(MERGE, event="other", minute=30)]
        self.poll(branches=["fix"], shas=[OTHER], limit=1)
        self.assertEqual({x["sha"] for x in self.snap["changes"]}, {HEAD, OTHER})

    def test_unrelated_branch_check_does_not_change_workstream(self):
        self.start["runs"] = [row("failure", name="other", branch="unrelated")]
        self.assertEqual(self.poll()["status"], "No evidence")

    def test_non_production_flag_blocks_production_claim(self):
        self.start["deployments"] = [row(production=False)]
        self.assertEqual(self.poll()["status"], "Incomplete")

    def test_no_repeated_identical_transitions_and_bound(self):
        self.poll()
        self.assertEqual(len(self.poll()["history"]), 1)
        for n in range(45):
            self.start["runs"] = [row("failure", "Tests", attempt=n)]
            item = self.poll()
        self.assertEqual(len(item["history"]), 40)
        self.assertIn("Tests failure", item["history"][-1]["summary"])

    def test_content_policy_includes_only_the_actual_script_for_each_refresh(self):
        self.src.events = [dict(head(), subject="__INTERVAL__ __SCRIPT_DIGEST__")]
        self.poll()
        for interval in [0, 60]:
            doc = p.render(self.snap, interval)
            runtime = doc.split("<script>")[1].split("</script>")[0]
            digest = base64.b64encode(hashlib.sha256(runtime.encode()).digest()).decode()
            self.assertIn(f"script-src 'sha256-{digest}'", doc)
            self.assertNotIn("script-src 'unsafe-inline'", doc)
            self.assertIn("__INTERVAL__ __SCRIPT_DIGEST__", doc)

    def test_html_escapes_commit_subject_and_uses_no_external_script(self):
        self.src.events = [dict(head(), subject="</script><link href='bad'>")]
        self.poll()
        html = p.render(self.snap)
        self.assertNotIn("</script><link", html)
        self.assertNotIn("<script src", html)
        self.assertIn("default-src 'none'", html)


class Receipts(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "personal-name.local.jsonl"
        self.out = Path(folder.name) / "output"
        self.push = dict(repo=REPO, kind="push", sha=HEAD, branch="main", time=when(1), subject="A")
        self.event = dict(repo=REPO, kind="deploy", sha=HEAD, name="production", attempt=1,
                          state="success", time=when(5))
        self.args = ["--offline", REPO, "--feed", str(self.path), "--out", str(self.out)]
        self.write(self.push, self.event)

    def write(self, *entries):
        self.path.write_text("".join(json.dumps(x) + "\n" for x in entries))

    def outcome(self):
        return p.observe(p.blank(REPO, "production", "offline"), None, feed=self.path, at=when(50))["changes"]

    def test_sample_and_timezones(self):
        path = p.ROOT / "examples/pipeline/receipts.jsonl"
        results = p.observe(p.blank(REPO, "production", "offline"), None, feed=path, at=when(50))
        self.assertEqual([x["status"] for x in results["changes"]], ["Deployed", "Waiting"])
        self.assertEqual(p.timestamp("2026-01-01T11:00:00+01:00"), p.timestamp(when(0)))

    def test_higher_attempt_beats_late_failure(self):
        self.write(self.push, dict(self.event, attempt=2), dict(self.event, time=when(15), state="failure"))
        self.assertEqual(self.outcome()[0]["status"], "Deployed")

    def test_latest_observation_in_attempt(self):
        self.write(self.push, dict(self.event, time=when(15), state="inactive"), self.event)
        self.assertEqual(self.outcome()[0]["status"], "Inactive")

    def test_conflict_is_rejected_even_out_of_order(self):
        self.write(self.push, dict(self.event, attempt=2), self.event, dict(self.event, state="failure"))
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            self.outcome()

    def test_earlier_invalid_receipt_cannot_hide_under_newer_success(self):
        self.write(dict(self.event, time=when(0)), dict(self.event, attempt=2), self.push)
        with self.assertRaisesRegex(ValueError, "predates"):
            self.outcome()
        self.write(self.push, dict(self.event, attempt=2**53))
        with self.assertRaises(ValueError):
            self.outcome()

    def test_repeated_offline_pushes_need_ids(self):
        self.write(self.push, dict(self.push, branch="other"), self.event)
        with self.assertRaisesRegex(ValueError, "push_id"):
            self.outcome()
        self.write(dict(self.push, push_id="a"), dict(self.push, branch="other", push_id="b"),
                   dict(self.event, push_id="b"))
        self.assertEqual([v["status"] for v in self.outcome()], ["No evidence", "Deployed"])

    def test_multiple_sources_cannot_both_credit_same_target(self):
        self.write(self.event)
        src = Source()
        src.data[HEAD]["deployments"] = [row()]
        current = p.observe(p.blank(REPO, "production", "github"), src, branches=["fix"], feed=self.path)
        self.assertEqual(current["changes"][0]["status"], "Incomplete")

    def test_orphan_supplement_warns_operator(self):
        self.write(dict(self.event, sha=OTHER))
        result = p.observe(p.blank(REPO, "production", "github"), Source(), branches=["fix"], feed=self.path)
        self.assertTrue(result["errors"])

    def test_invalid_receipts(self):
        for changes in (dict(time=when(55)), dict(time=when(0)), dict(time="2026-01-01T00:00:00"),
                        dict(kind="other"), dict(repo="unknown/test"), dict(sha=OTHER), dict(sha="1" * 8),
                        dict(sha="0" * 40), dict(state="green"), dict(attempt=True), dict(attempt=-1),
                        dict(name="prod\n"), dict(url="http://example.invalid"), dict(push_id="other")):
            self.write(self.push, dict(self.event, **changes))
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.outcome()

    def test_duplicate_json_keys_rejected(self):
        self.path.write_text(self.path.read_text().replace('"state": "success"', '"state":"failure","state":"success"'))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.outcome()

    def test_watch_bounded_and_no_source_path_leak(self):
        with patch("tools.pipeline.time.sleep") as sleep, redirect_stdout(StringIO()):
            self.assertEqual(p.main(self.args + ["--watch", "90", "--cycles", "2"]), 0)
        sleep.assert_called_once_with(90)
        text = (self.out / "index.html").read_text()
        self.assertNotIn("personal-name", text)
        self.assertIn("refresh=0", text)
        self.assertEqual((self.out / "state.json").stat().st_mode & 0o777, 0o600)

    def test_keyboard_interrupt_leaves_last_report_static(self):
        with patch("tools.pipeline.time.sleep", side_effect=KeyboardInterrupt), redirect_stdout(StringIO()):
            with self.assertRaises(KeyboardInterrupt):
                p.main(self.args + ["--watch", "90", "--cycles", "2"])
        html = (self.out / "index.html").read_text()
        self.assertIn("refresh=0", html)
        self.assertEqual(html, p.render(json.loads((self.out / "state.json").read_text())))

    def test_mixing_snapshots_refused(self):
        with redirect_stdout(StringIO()):
            p.main(self.args)
        before = (self.out / "state.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "Different monitor"):
            p.main(self.args + ["--target", "staging"])
        self.assertEqual((self.out / "state.json").read_bytes(), before)

    def test_lock_prevents_overwrite(self):
        self.out.mkdir()
        with (self.out / ".watch.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                p.main(self.args)

    def test_existing_unrelated_file_preserved(self):
        self.out.mkdir()
        index = self.out / "index.html"
        index.write_text("test")
        with self.assertRaises(ValueError):
            p.main(self.args)
        self.assertEqual(index.read_text(), "test")

    def test_invalid_options(self):
        for args in (["--watch", "5"], ["--cycles", "0"], ["--limit", "100"], ["--workers", "0"],
                     ["--branch", "main"], ["--pr", "12"], ["--target", "   "]):
            with self.subTest(args=args), self.assertRaises(ValueError):
                p.main(self.args + args)


if __name__ == "__main__":
    unittest.main()
