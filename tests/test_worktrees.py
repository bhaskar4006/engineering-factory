"""Exercise real, local Git worktrees inside disposable synthetic repositories."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import worktrees as wt

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/worktrees.json"


def local(repo, *args):
    cmd = ["git", "-C", str(repo), "-c", "user.name=Factory test",
           "-c", "user.email=fixture@example.invalid", *args]
    env = dict(PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    return subprocess.run(cmd, check=True, capture_output=True, env=env, timeout=30,
                          encoding="utf-8").stdout.strip()


class Compare(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.first = json.loads(EXAMPLE.read_text())
        self.other = json.loads(EXAMPLE.with_name("worktrees-peer.json").read_text())

    def compare(self, *inputs, exit_code=1):
        output = StringIO()
        with patch.object(wt, "git", side_effect=AssertionError("unexpected Git command")), \
                redirect_stdout(output), redirect_stderr(StringIO()):
            self.assertEqual(wt.main(["compare", *map(str, inputs)]), exit_code)
        if exit_code == 2:
            self.assertEqual(output.getvalue(), "")
            return
        self.assertNotIn(str(self.root), output.getvalue())
        self.assertNotIn("sensitive details", output.getvalue())
        return json.loads(output.getvalue())

    def test_readers_can_share_context_and_compare_does_not_create_worktrees(self):
        peer = self.root / "draft.local.json"
        self.other["tasks"][0]["purpose"] = "sensitive details"
        peer.write_text(json.dumps(self.other))
        result = self.compare(EXAMPLE, peer)
        self.assertEqual(result["tasks"], 4)
        self.assertEqual(result["overlapping_pairs"], 1)
        self.assertEqual(result["tasks_with_file_overlap"], 2)
        self.assertEqual(result["examples"], [[
            dict(task="1/csv-export", access="writes", path="tools/dashboard.py"),
            dict(task="2/queue-research", access="reads", path="tools/dashboard.py")]])
        self.other["tasks"][0]["reads"].remove("tools/dashboard.py")
        peer.write_text(json.dumps(self.other))
        self.assertEqual(self.compare(EXAMPLE, peer, exit_code=0)["examples"], [])
        self.assertEqual(list(self.root.iterdir()), [peer])

    def test_conflicts_include_file_directory_swaps_and_are_counted_once(self):
        self.other["tasks"][0].update(writes=["tools/Dashboard.PY/config.json", "tests/test_dashboard.py"], reads=[])
        for plans in ([self.first, self.other], [self.other, self.first]):
            result = wt.compare(plans)
            self.assertEqual(result["overlapping_pairs"], 1)
            self.assertEqual(result["tasks_with_file_overlap"], 2)
            self.assertEqual(len(result["examples"]), 1)
        self.other["tasks"][0]["writes"] = ["tools/Dashboard.PY/config.json"]
        self.assertEqual(wt.compare([self.first, self.other])["overlapping_pairs"], 1)

    def test_different_base_or_duplicate_task_name_merits_a_check(self):
        peer = self.root / "other.json"
        self.other["tasks"][0]["reads"] = ["tools/cost.py"]
        self.other["base"] = "release"
        peer.write_text(json.dumps(self.other))
        self.assertFalse(self.compare(EXAMPLE, peer)["same_base_name"])
        self.other["base"] = "main"
        self.other["tasks"][0]["id"] = "csv-export"
        peer.write_text(json.dumps(self.other))
        self.assertEqual(self.compare(EXAMPLE, peer)["repeated_task_ids"], ["csv-export"])

    def test_dense_results_have_a_bounded_preview_and_full_counts(self):
        plans = [dict(base="main", tasks=[dict(id=f"fix-{i}", writes=["shared"], reads=[], purpose="edit")])
                 for i in range(64)]
        report = wt.compare(plans)
        self.assertEqual(report["overlapping_pairs"], 2016)
        self.assertEqual(len(report["examples"]), 50)
        self.assertEqual(report["omitted_pairs"], 1966)
        with self.assertRaises(ValueError):
            wt.compare(plans + plans)
        extra = deepcopy(self.first)
        extra["tasks"].extend(plans[0]["tasks"])
        with self.assertRaisesRegex(ValueError, "128 tasks"):
            wt.compare([self.first] * 63 + [extra])

    def test_refuse_unsafe_or_unrelated_inputs(self):
        link = self.root / "link"
        link.symlink_to(EXAMPLE)
        other = self.root / "other"
        other.write_text('{"base":"main","base":"main","tasks":[]}')
        for args in [[], [link], [self.root], [other], ["--repo", self.root],
                     [EXAMPLE, "--approve", "guess"], [EXAMPLE] * 64]:
            self.compare(EXAMPLE, *args, exit_code=2)


class Worktrees(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = self.root / "trusted local"
        self.repo.mkdir()
        self.container = self.root / "trusted local.worktrees"
        self.manifest = json.loads(EXAMPLE.read_text())
        self.first, self.second = self.manifest["tasks"]
        local(self.repo, "init", "-b", "main", "--quiet")
        for item in self.manifest["tasks"]:
            for name in item["reads"] + item["writes"]:
                target = self.repo / name
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_text("committed content\n")
        (self.repo / "pointer").symlink_to("docs", target_is_directory=True)
        local(self.repo, "add", ".")
        local(self.repo, "commit", "--quiet", "-m", "fixture")
        self.base = local(self.repo, "rev-parse", "HEAD")

    def status(self):
        return wt.report(self.repo, self.manifest, "status")

    def states(self):
        return [t["status"] for t in self.status()["tasks"]]

    def test_multitask_guide_keeps_read_only_research_separate(self):
        source = EXAMPLE.with_name("multitask.json")
        manifest = json.loads(source.read_bytes())
        writer, reader = manifest["tasks"]
        self.assertFalse(reader["writes"])
        self.assertEqual(set(writer["reads"]) & set(reader["reads"]), {"examples/greeter/README.md"})
        paths = set(writer["reads"] + reader["reads"] + writer["writes"])
        for name in paths:
            original = source.parent.parent / name
            if original.exists():
                target = self.repo / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(original.read_bytes())
        local(self.repo, "add", "examples/greeter")
        local(self.repo, "commit", "--quiet", "-m", "greeting")
        plan = wt.report(self.repo, manifest)
        ready = wt.create(self.repo, manifest, plan["approval"])
        self.assertEqual([row["status"] for row in ready["tasks"]], ["ready", "ready"])
        build, inspect = (Path(row["path"]) for row in ready["tasks"])
        name = writer["writes"][0]
        current = (self.repo / name).read_bytes()
        (build / name).write_text("# work in progress")
        self.assertEqual((inspect / name).read_bytes(), current)
        self.assertEqual((self.repo / name).read_bytes(), current)
        self.assertEqual([row["status"] for row in wt.recheck(plan)["tasks"]], ["changed", "ready"])

    def test_cli_creates_once_at_approved_commit_and_preserves_source(self):
        def call(action, *extra):
            out = StringIO()
            with redirect_stdout(out):
                self.assertEqual(wt.main([action, str(EXAMPLE), "--repo", str(self.repo), *extra]), 0)
            return json.loads(out.getvalue())

        dirty = self.repo / self.first["writes"][0]
        dirty.write_text("local edit\n")
        (self.repo / "untracked").write_text("private\n")
        initial = local(self.repo, "status", "--porcelain")
        before = call("plan")
        self.assertEqual(before["base_sha"], self.base)
        self.assertEqual([t["status"] for t in wt.recheck(before)["tasks"]], ["pending", "pending"])
        self.assertFalse(self.container.exists())
        fake_hook = self.repo / ".git/hooks/post-checkout"
        fake_hook.write_text("#!/bin/sh\ntouch ran-hook\n")
        fake_hook.chmod(0o700)
        result = call("create", "--approve", before["approval"])
        again = call("create", "--approve", before["approval"])
        self.assertEqual(result, again)
        self.assertEqual(call("status"), wt.recheck(before))
        self.assertEqual(wt.recheck(result), call("status"))
        self.assertEqual(result["approval"], before["approval"])
        for job in result["tasks"]:
            target = Path(job["path"])
            self.assertEqual(target, self.container / job["id"])
            self.assertEqual(job["status"], "ready")
            self.assertEqual(local(target, "branch", "--show-current"), "factory/" + job["id"])
            self.assertEqual(local(target, "rev-parse", "HEAD"), self.base)
            self.assertFalse((target / "ran-hook").exists())
            self.assertFalse((target / "untracked").exists())
            self.assertEqual((target / dirty.relative_to(self.repo)).read_text(), "committed content\n")
        self.assertEqual(local(self.repo, "status", "--porcelain"), initial)
        self.assertEqual(dirty.read_text(), "local edit\n")

    def test_cli_rejects_misplaced_or_incomplete_approval(self):
        with redirect_stderr(StringIO()):
            for argv in [["plan", str(EXAMPLE), "--approve", "x"], ["create", str(EXAMPLE)],
                         ["create", str(EXAMPLE), "--approve", "bad"]]:
                self.assertEqual(wt.main([*argv, "--repo", str(self.repo)]), 2)
        self.assertFalse(self.container.exists())

    def test_base_and_edited_plan_drift(self):
        before = self.status()
        for key, value in [("purpose", "different"), ("writes", ["new/path.py"]), ("reads", [])]:
            with patch.dict(self.first, {key: value}):
                with self.assertRaisesRegex(ValueError, "Approval"):
                    wt.create(self.repo, self.manifest, before["approval"])
        local(self.repo, "commit", "-q", "--allow-empty", "-m", "base moved")
        self.assertNotEqual(before["approval"], self.status()["approval"])
        with self.assertRaisesRegex(ValueError, "Approval"):
            wt.create(self.repo, self.manifest, before["approval"])
        with self.assertRaisesRegex(ValueError, "base changed"):
            wt.recheck(before)
        self.assertFalse(self.container.exists())

    def test_existing_branch_binds_each_task_to_the_original_scope(self):
        before = self.status()
        wt.create(self.repo, self.manifest, before["approval"])
        one = dict(base="main", tasks=[self.first])
        self.assertEqual(wt.report(self.repo, one)["tasks"][0]["status"], "ready")
        for change in (dict(purpose="A different task"), dict(reads=[]), dict(writes=["new.md"])):
            new = dict(base="main", tasks=[self.first | change])
            plan = wt.report(self.repo, new)
            self.assertEqual(plan["tasks"][0]["status"], "conflict")
            with self.assertRaisesRegex(ValueError, "conflicting"):
                wt.create(self.repo, new, plan["approval"])
        local(self.repo, "branch", "also-main", "main")
        switched = wt.report(self.repo, one | dict(base="also-main"))
        self.assertEqual(switched["tasks"][0]["status"], "conflict")
        self.assertEqual(self.states(), ["ready", "ready"])
        local(self.repo, "commit", "-qm", "advance", "--allow-empty")
        self.assertEqual(self.states(), ["changed", "changed"])

    def test_old_pending_plans_recheck_other_active_writers_and_readers(self):
        first = dict(base="main", tasks=[self.first | dict(writes=["tools/dashboard.py", "future/item"])])
        rows = [
            dict(writes=["tools/DASHBOARD.PY"], reads=[]),
            dict(writes=["docs/dashboard.md"], reads=[]),
            dict(writes=[], reads=["tools/dashboard.py"]),
            dict(writes=["future"], reads=[]),
        ]
        peers = [dict(base="main", tasks=[self.second | row]) for row in rows]
        pending = [wt.report(self.repo, m) for m in peers]
        self.assertTrue(all(p["tasks"][0]["status"] == "pending" for p in pending))
        before = wt.report(self.repo, first)
        wt.create(self.repo, first, before["approval"])
        active = Path(before["tasks"][0]["path"])
        (active / "tools/dashboard.py").write_text("colleague's unfinished edit")
        for request, old in zip(peers, pending, strict=True):
            self.assertEqual(wt.recheck(old)["tasks"][0]["status"], "conflict")
            self.assertEqual(wt.report(active, request)["tasks"][0]["status"], "conflict")
            with self.assertRaisesRegex(ValueError, "conflicting"):
                wt.create(self.repo, request, old["approval"])
            self.assertFalse(Path(old["tasks"][0]["path"]).exists())
        self.assertEqual((active / "tools/dashboard.py").read_text(), "colleague's unfinished edit")

    def test_shared_reads_ordinary_worktrees_and_scope_lifetime(self):
        ordinary = self.root / "ordinary"
        local(self.repo, "worktree", "add", "-qb", "separate", str(ordinary), self.base)
        (ordinary / "tools/dashboard.py").write_text("other developer")
        first = dict(base="main", tasks=[self.first])
        active = wt.create(self.repo, first, wt.report(self.repo, first)["approval"])
        path = Path(active["tasks"][0]["path"])
        record = Path(local(path, "rev-parse", "--absolute-git-dir")) / wt.SCOPE_FILE
        self.assertEqual((path / local(path, "rev-parse", "--git-path", wt.SCOPE_FILE)).resolve(), record)
        self.assertEqual(record.stat().st_mode & 0o077, 0)
        self.assertEqual(json.loads(record.read_text())["task"], self.first)
        self.assertEqual(local(path, "status", "--porcelain"), "")
        shared = dict(base="main", tasks=[self.second | dict(reads=self.first["reads"])])
        wt.create(self.repo, shared, wt.report(self.repo, shared)["approval"])
        self.assertEqual(wt.report(self.repo, first)["tasks"][0]["status"], "ready")
        new = dict(base="main", tasks=[self.first | dict(id="new-writer")])
        self.assertEqual(wt.report(self.repo, new)["tasks"][0]["status"], "conflict")
        local(self.repo, "worktree", "remove", str(path))
        self.assertFalse(record.exists())
        self.assertEqual(wt.report(self.repo, new)["tasks"][0]["status"], "pending")
        self.assertEqual((ordinary / "tools/dashboard.py").read_text(), "other developer")

    def test_missing_damaged_and_linked_records_never_adopt_a_worktree(self):
        before = self.status()
        wt.create(self.repo, self.manifest, before["approval"])
        path = Path(before["tasks"][0]["path"])
        note = Path(local(path, "rev-parse", "--absolute-git-dir")) / wt.SCOPE_FILE
        saved = self.root / "saved"
        note.rename(saved)
        self.assertEqual(self.states(), ["conflict", "ready"])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            wt.create(self.repo, self.manifest, before["approval"])
        for raw in ('{"base":"main","base":"other"}', '{}', ' ' * 32769):
            note.write_text(raw)
            with self.assertRaisesRegex(ValueError, "invalid factory scope"):
                self.status()
        note.rename(self.root / "invalid")
        note.symlink_to(saved)
        with self.assertRaisesRegex(ValueError, "invalid factory scope"):
            self.status()

    def test_a_competing_creator_fails_before_branch_creation(self):
        import fcntl

        plan = self.status()
        fd = os.open(self.repo / ".git", os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = subprocess.run([sys.executable, "-B", wt.__file__, "create", str(EXAMPLE),
                                     "--repo", str(self.repo), "--approve", plan["approval"]],
                                    env={"PATH": os.environ["PATH"]}, timeout=10,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Another factory creator", result.stderr)
            self.assertFalse(self.container.exists())
        finally:
            os.close(fd)
        self.assertEqual(self.states(), ["pending", "pending"])
        wt.create(self.repo, self.manifest, plan["approval"])

    def test_sibling_or_branch_collision_blocks_all_new_work(self):
        plan = self.status()
        second = plan["tasks"][1]
        self.container.mkdir()
        existing = Path(second["path"])
        existing.mkdir()
        self.assertEqual(self.states(), ["pending", "conflict"])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            wt.create(self.repo, self.manifest, plan["approval"])
        self.assertFalse(Path(plan["tasks"][0]["path"]).exists())
        existing.rename(self.container / "preserved")
        local(self.repo, "branch", second["branch"])
        self.assertEqual(self.states(), ["pending", "conflict"])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            wt.create(self.repo, self.manifest, plan["approval"])
        self.assertFalse(Path(plan["tasks"][0]["path"]).exists())

    def test_no_symlink_destinations(self):
        outside = self.root / "other"
        outside.mkdir()
        self.container.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            self.status()
        self.container.rename(self.root / "old-link")
        self.container.mkdir()
        (self.container / self.first["id"]).symlink_to(outside, target_is_directory=True)
        self.assertEqual(self.states(), ["conflict", "pending"])
        self.assertEqual(list(outside.iterdir()), [])

    def test_detect_new_commits_edits_and_branch_switch(self):
        plan = self.status()
        wt.create(self.repo, self.manifest, plan["approval"])
        first, second = [Path(row["path"]) for row in plan["tasks"]]
        (first / "local-note").write_text("keep")
        local(second, "commit", "--allow-empty", "-qm", "change")
        self.assertEqual(self.states(), ["changed", "changed"])
        with self.assertRaisesRegex(ValueError, "changed"):
            wt.create(self.repo, self.manifest, plan["approval"])
        self.assertEqual((first / "local-note").read_text(), "keep")
        local(first, "switch", "-c", "another")
        self.assertEqual(self.states(), ["conflict", "changed"])

    def test_new_ignored_destination_cannot_be_silently_reused(self):
        self.first["writes"] = ["new.py"]
        plan = self.status()
        wt.create(self.repo, self.manifest, plan["approval"])
        first = Path(plan["tasks"][0]["path"])
        (self.repo / ".git/info/exclude").write_text("/new.py\n")
        (first / "new.py").write_text("keep")
        self.assertFalse(local(first, "status", "--porcelain"))
        self.assertEqual(self.states(), ["changed", "ready"])
        (first / "new.py").rename(self.root / "kept")
        (first / "new.py").symlink_to(self.root / "kept")
        self.assertEqual(self.states(), ["conflict", "ready"])

    def test_partial_failure_resume_preserves_ready_worktree(self):
        plan = self.status()
        run_git = wt.git

        def interrupted(repo, *args):
            if args[:2] == ("worktree", "add") and plan["tasks"][1]["branch"] in args:
                raise ValueError("synthetic interruption")
            return run_git(repo, *args)

        with patch.object(wt, "git", side_effect=interrupted), self.assertRaisesRegex(ValueError, "synthetic"):
            wt.create(self.repo, self.manifest, plan["approval"])
        self.assertEqual(self.states(), ["ready", "pending"])
        result = wt.create(self.repo, self.manifest, plan["approval"])
        self.assertEqual([row["status"] for row in result["tasks"]], ["ready", "ready"])

    def test_paths_at_base_and_non_root_checkout(self):
        for field, path in [("reads", "missing"), ("writes", "pointer"), ("reads", "docs"),
                            ("writes", "pointer/nested.py"), ("writes", "tools/dashboard.py/new.py")]:
            with self.subTest(path=path), patch.dict(self.first, {field: [path]}):
                with self.assertRaises(ValueError):
                    self.status()
        with patch.dict(self.first, {"writes": ["future/new file.py"]}):
            self.assertEqual(self.states(), ["pending", "pending"])
        with self.assertRaisesRegex(ValueError, "root"):
            wt.report(self.repo / "docs", self.manifest)

    def test_recheck_rejects_forged_fields(self):
        plan = self.status()
        for key, value in [("path", str(self.repo)), ("branch", "main"), ("status", "bogus"),
                           ("purpose", "different"), ("id", "other"), ("extra", "unknown")]:
            forged = deepcopy(plan)
            forged["tasks"][0][key] = value
            with self.assertRaises(ValueError):
                wt.recheck(forged)
        for key, value in [("mode", "other"), ("schema", True), ("base_sha", "abc"),
                           ("approval", "0" * 64), ("repo", "/missing-checkout")]:
            with self.assertRaises(ValueError):
                wt.recheck(plan | {key: value})
        # State is always refreshed from Git, even if a saved snapshot claimed readiness.
        plan["tasks"][0]["status"] = "ready"
        self.assertEqual(wt.recheck(plan)["tasks"][0]["status"], "pending")

    def test_scope_validation(self):
        for name, value in [("id", "bad/name"), ("id", self.second["id"]), ("purpose", "a\nb"),
                            ("writes", ["../temp"]), ("reads", [".git/config"]),
                            ("reads", ["/abs"]), ("writes", ["dir/**"]), ("reads", ["x//y"]),
                            ("writes", ["duplicate", "DUPLICATE"]), ("writes", ["docs/cost.md"]),
                            ("reads", ["tests/TEST_COST.PY"]), ("writes", ["tests/test_cost.py/detail"]),
                            ("reads", "abc"), ("extra", True)]:
            with self.subTest(name=name, value=value), patch.dict(self.first, {name: value}):
                with self.assertRaises(ValueError):
                    wt.validate(self.manifest)
        with patch.dict(self.second, {"reads": self.first["reads"], "writes": []}):
            wt.validate(self.manifest)
        with self.assertRaises(ValueError):
            wt.validate(self.manifest | {"tasks": self.manifest["tasks"] * 10})
        with self.assertRaises(ValueError):
            json.loads('{"base":"main","base":"other"}', object_pairs_hook=wt.unique)


if __name__ == "__main__":
    unittest.main()
