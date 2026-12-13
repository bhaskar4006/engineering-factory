"""Exercise real, local Git worktrees inside disposable synthetic repositories."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import worktrees as wt

EXAMPLE = Path(__file__).resolve().parent / "examples/worktrees.json"


def local(repo, *args):
    cmd = ["git", "-C", str(repo), "-c", "user.name=Factory test",
           "-c", "user.email=fixture@example.invalid", *args]
    env = dict(PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    return subprocess.run(cmd, check=True, capture_output=True, env=env, timeout=30,
                          encoding="utf-8").stdout.strip()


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
            self.assertEqual((target / dirty.name).read_text(), "committed content\n")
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
                            ("writes", "pointer/nested.py"), ("writes", "dashboard.py/new.py")]:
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
                            ("reads", ["TEST_COST.PY"]), ("writes", ["test_cost.py/detail"]),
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
