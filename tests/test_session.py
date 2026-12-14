"""Exercise the worktree launcher in temporary Git repos. Never start a live AI client."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import unittest
from unittest.mock import patch

import session
from tools import worktrees as wt


def git(repo, *cmd):
    return wt.git(repo, *cmd)


def example(root):
    root.mkdir()
    git(root, "init", "--quiet", "--template=", "-b", "main")
    (root / "price.js").write_text("export const price = 30\n")
    git(root, "add", "price.js")
    save(root)
    return root


def save(root):
    git(root, "-c", "user.name=Test", "-c", "user.email=fixture@example.invalid",
        "commit", "-qm", "example")


def narrow():
    return dict(base="main", tasks=[dict(id="price", purpose="Correct the total",
                                         reads=[], writes=["price.js"])])


class Invocation(unittest.TestCase):
    def test_explicit_requests_are_single_literal_arguments(self):
        for client, prefix in [("claude", "/"), ("codex", "$")]:
            goal = "Keep $5 once. Check 'quotes' and (parentheses) & spaces."
            self.assertEqual(session.invocation(client, goal),
                             [client, prefix + "factory-goal " + goal])
            self.assertEqual(session.invocation(client, None), [client])
        self.assertEqual(session.invocation("kiro", None), ["kiro-cli", "--v3"])
        with self.assertRaises(ValueError):
            session.invocation("kiro", "edit")

    def test_reject_ambiguous_prompts(self):
        for goal in ["", "  ", "a\nb", "\x00", "a" * 1201, "$factory-goal a", " /factory-goal b"]:
            with self.assertRaises(ValueError):
                session.invocation("codex", goal)

    def test_no_accidental_launch_or_nested_git_environment(self):
        for args in [["--goal", "fix"], ["--open", "--prepare"], ["--client", "unknown"]]:
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                session.main([".", "--client", "codex", *args])
        with patch.dict(os.environ, {"GIT_DIR": "/elsewhere"}), patch.object(session, "one_project") as start:
            with redirect_stderr(StringIO()):
                self.assertEqual(session.main([".", "--client", "codex", "--open"]), 2)
            start.assert_not_called()

    def test_open_does_not_use_shell_or_stay_in_different_directory(self):
        original = Path.cwd()
        with TemporaryDirectory() as tmp, patch.object(os, "execv") as invoke:
            argv = ["/client", "one literal goal"]
            session.launch(tmp, argv)
            invoke.assert_called_once_with("/client", argv)
            self.assertEqual(Path.cwd(), original)


@unittest.skipUnless(shutil.which("git"), "requires Git")
class ProjectSession(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = example(self.root / "Example store")
        self.target = self.root / "Example store.worktrees" / "project"

    def call(self, *args, client="codex", repo=None):
        buf = StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            code = session.main([str(repo or self.repo), "--client", client, *args])
        return code, buf.getvalue()

    def test_preview_is_read_only(self):
        before = git(self.repo, "show-ref")
        code, output = self.call()
        self.assertEqual(code, 0, output)
        self.assertIn("Preview only", output)
        self.assertIn(git(self.repo, "rev-parse", "HEAD"), output)
        self.assertFalse(self.target.parent.exists())
        self.assertEqual(git(self.repo, "show-ref"), before)

    def test_two_projects_have_independent_goals_and_tools(self):
        second = example(self.root / "shipping")
        (self.repo / "price.js").write_text("local changes")
        with patch.object(session, "launch") as launch:
            for repo, client, config in [(self.repo, "codex", ".agents"), (second, "claude", ".claude")]:
                code, output = self.call("--prepare", client=client, repo=repo)
                self.assertEqual(code, 0, output)
                project = wt.container_for(repo) / "project"
                self.assertEqual(git(project, "branch", "--show-current"), "factory/project")
                self.assertEqual(git(project, "rev-parse", "HEAD"), git(repo, "rev-parse", "main"))
                self.assertTrue((project / config / "skills/factory-goal/SKILL.md").is_file())
                self.assertEqual((project / session.CHECKER).read_bytes(),
                                 (session.skills.ROOT / "contract.py").read_bytes())
                self.assertEqual((project / "price.js").read_text(), "export const price = 30\n")
                self.assertFalse((repo / config).exists())
            launch.assert_not_called()
        self.assertEqual((self.repo / "price.js").read_text(), "local changes")
        self.assertNotEqual(git(second, "rev-parse", "--absolute-git-dir"),
                            git(self.repo, "rev-parse", "--absolute-git-dir"))

    def test_launch_once_and_do_not_reuse_dirty_workspace(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(session, "launch") as run, \
                patch.object(session, "executable", return_value="/bin/codex"):
            code, output = self.call("--open", "--goal", "Avoid duplicate discounts")
            self.assertEqual(code, 0, output)
            run.assert_called_once_with(self.target, ["/bin/codex", "$factory-goal Avoid duplicate discounts"])
            (self.target / "price.js").write_text("work in progress")
            self.assertEqual(self.call("--open")[0], 2)
            self.assertEqual(self.call("--prepare", "--name", "second")[0], 2)
            run.assert_called_once()
            self.assertEqual((self.target / "price.js").read_text(), "work in progress")

    def test_kiro_regular_agent_only(self):
        code, output = self.call("--prepare", client="kiro")
        self.assertEqual(code, 0, output)
        self.assertTrue((self.target / ".kiro/skills/factory-goal/SKILL.md").is_file())
        self.assertFalse((self.target / ".kiro/agents").exists())

    def test_new_branch_and_local_base(self):
        git(self.repo, "branch", "release")
        code, output = self.call("--prepare", "--base", "release", "--name", "receipt")
        self.assertEqual(code, 0, output)
        self.assertEqual(git(self.target.parent / "receipt", "branch", "--show-current"), "factory/receipt")

    def test_missing_cli_stops_before_creating_anything(self):
        with patch.object(shutil, "which", return_value=None):
            self.assertEqual(self.call("--open")[0], 2)
        self.assertFalse(self.target.parent.exists())

    def test_existing_branch_or_symlink_is_never_overwritten(self):
        self.target.parent.symlink_to(self.repo, target_is_directory=True)
        self.assertEqual(self.call("--prepare")[0], 2)
        self.target.parent.unlink()
        git(self.repo, "branch", "factory/project")
        self.assertEqual(self.call("--prepare")[0], 2)
        self.assertFalse(self.target.exists())

    def test_stale_snapshot_cannot_start(self):
        manifest, plan = session.one_project(self.repo, "codex", "project")
        (self.repo / "price.js").write_text("updated")
        git(self.repo, "add", "price.js")
        save(self.repo)
        with self.assertRaisesRegex(ValueError, "Approval mismatch"):
            session.prepare(manifest, plan, "codex")
        self.assertFalse(self.target.exists())

    def test_a_second_launcher_cannot_claim_a_ready_worktree_after_preview(self):
        manifest, preview = session.one_project(self.repo, "codex", "project")
        wt.create(self.repo, manifest, preview["approval"])
        with self.assertRaisesRegex(ValueError, "Another session claimed"):
            session.prepare(manifest, preview, "codex")
        self.assertFalse((self.target / session.CHECKER).exists())
        self.assertFalse((self.target / ".agents").exists())

    def test_root_scope_interlocks_with_file_specific_work(self):
        broad, _ = session.one_project(self.repo, "codex", "project")
        scoped = narrow()
        for sequence in ([broad, scoped], [scoped, broad]):
            self.assertEqual(wt.compare(sequence)["overlapping_pairs"], 1)
        old = wt.report(self.repo, scoped)
        wt.create(self.repo, scoped, old["approval"])
        self.assertEqual(self.call("--prepare")[0], 2)

    def test_scope_root_cannot_be_mixed_with_other_paths(self):
        row = narrow()["tasks"][0]
        for edits in [dict(writes=[".", "other"]), dict(reads=["."]), dict(writes=["."], reads=["x"])]:
            with self.assertRaises(ValueError):
                wt.validate(dict(base="main", tasks=[row | edits]))

    def test_no_launch_when_local_tool_is_different(self):
        tool = self.repo / session.CHECKER
        tool.parent.mkdir()
        tool.write_text("existing implementation")
        git(self.repo, "add", session.CHECKER)
        save(self.repo)
        with patch.object(session, "launch") as launch, patch.object(session, "executable", return_value="/bin/claude"):
            code, output = self.call("--open", client="claude")
            self.assertEqual(code, 2)
            self.assertIn("Different local tool", output)
            launch.assert_not_called()
        self.assertEqual(tool.read_text(), "existing implementation")
        self.assertFalse(self.target.parent.exists())
        self.assertNotIn("refs/heads/factory/project", git(self.repo, "show-ref"))
        self.assertEqual(wt.report(self.repo, narrow())["tasks"][0]["status"], "pending")

    def test_preview_preflights_the_pinned_branch_not_uncommitted_tools(self):
        git(self.repo, "branch", "feature/c++")
        source = self.repo / ".agents/skills/factory-goal/SKILL.md"
        source.parent.mkdir(parents=True)
        source.write_text("a prior goal")
        self.assertEqual(self.call()[0], 0)
        git(self.repo, "add", ".agents")
        save(self.repo)
        source.unlink()
        for client in ("codex", "kiro"):
            code, message = self.call(client=client)
            self.assertEqual(code, 2)
            self.assertIn("Different local tool", message)
            self.assertFalse(self.target.parent.exists())
        self.assertEqual(self.call("--base", "feature/c++", "--prepare")[0], 0)
        self.assertTrue((self.target / session.CHECKER).is_file())

    def test_identical_committed_tooling_can_be_reused(self):
        additions = session.setup_files(self.repo, "codex")
        session.skills.install(self.repo, additions)
        git(self.repo, "add", ".agents", ".factory-tools")
        save(self.repo)
        code, text = self.call("--prepare")
        self.assertEqual(code, 0, text)
        self.assertEqual(git(self.target, "status", "--porcelain"), "")

    def test_extra_files_and_commands_stop_before_reservation(self):
        for relative in (".claude/commands/factory-goal.md",
                         ".claude/skills/factory-goal/extra.txt",
                         ".kiro/skills/factory-goal/other.md",
                         ".agents/skills/factory-goal/agents/extra.yml"):
            path = self.repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("local")
            git(self.repo, "add", relative)
        save(self.repo)
        for client in ("claude", "codex", "kiro"):
            self.assertEqual(self.call("--prepare", client=client)[0], 2)
            self.assertFalse(self.target.parent.exists())

    def test_conflicting_parent_or_case_never_creates_a_worktree(self):
        (self.repo / ".AGENTS").mkdir()
        (self.repo / ".AGENTS/keep").write_text("placeholder")
        (self.repo / ".kiro").symlink_to("price.js")
        git(self.repo, "add", ".AGENTS", ".kiro")
        save(self.repo)
        for client in ("codex", "kiro"):
            self.assertEqual(self.call("--prepare", client=client)[0], 2)
            self.assertFalse(self.target.parent.exists())


if __name__ == "__main__":
    unittest.main()
