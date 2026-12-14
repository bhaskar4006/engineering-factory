"""Offline installer checks for independent factory-goal project sessions."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import skills


CLIENTS = {
    "codex": (".agents/skills/factory-goal/agents/openai.yaml", ".agents/skills/factory-goal/SKILL.md"),
    "claude": (".claude/skills/factory-goal/SKILL.md",),
    "kiro": (".kiro/skills/factory-goal/SKILL.md",),
}
GOAL_FILES = tuple(path for group in CLIENTS.values() for path in group)


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class GoalInstall(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def cli(self, *args):
        output = StringIO()
        with redirect_stdout(output):
            skills.main([str(self.root), *args])
        return output.getvalue()

    def test_one_project_command_in_each_client(self):
        for client, expected in {**CLIENTS, "all": GOAL_FILES}.items():
            with self.subTest(client=client):
                plan = skills.plan(self.root, client, goal_only=True)
                self.assertEqual(tuple(plan), expected)
                self.assertEqual(plan, {path: (skills.ROOT / path).read_bytes() for path in expected})
        policy, codex, claude, kiro = (skills.project_content(path).decode() for path in GOAL_FILES)
        self.assertIn("allow_implicit_invocation: false", policy)
        self.assertIn("$factory-goal", codex)
        self.assertIn("disable-model-invocation: true", claude)
        self.assertNotRegex(claude, r"(?m)^(agent|context|hooks):")
        self.assertIn("If loaded automatically", kiro)

    def test_upgrade_ignores_unrelated_customized_commands_and_guide(self):
        for path in (".agents/skills/factory-research/SKILL.md", ".claude/commands/factory-grill.md",
                     ".kiro/agents/factory-guide.md", ".kiro/agents/factory-guide.json", "AGENTS.md",
                     ".claude/settings.json", ".kiro/skills/factory-design/SKILL.md", "src/Price.kt"):
            local = self.root / path
            local.parent.mkdir(parents=True, exist_ok=True)
            local.write_text("local customization")
        before = files(self.root)
        args = ("--client", "all", "--goal-only")
        preview = self.cli(*args)
        self.assertEqual(before, files(self.root))
        self.assertEqual(preview.count("ADD  "), 4)
        self.assertIn("within client permissions", preview)
        self.assertNotIn("enter /factory-goal", preview)
        result = self.cli(*args, "--install")
        self.assertIn("Added 4 files", result)
        self.assertIn("enter $factory-goal", result)
        self.assertIn("enter /factory-goal", result)
        expected = before | {path: (skills.ROOT / path).read_bytes() for path in GOAL_FILES}
        self.assertEqual(files(self.root), expected)
        self.assertIn("Added 0 files", self.cli(*args, "--install"))
        self.assertEqual(files(self.root), expected)

    def test_additive_modes_do_not_change_defaults(self):
        normal = skills.plan(self.root, "all")
        build = skills.plan(self.root, "all", with_build=True)
        goal = skills.plan(self.root, "all", goal_only=True)
        self.assertEqual((len(normal), len(build), len(goal)), (16, 21, 4))
        self.assertEqual(skills.plan(self.root, "all", with_goal=True), normal | goal)
        self.assertEqual(skills.plan(self.root, "all", with_goal=True, with_build=True), build | goal)
        self.assertIn("Added 20 files", self.cli("--client", "all", "--with-goal", "--install"))
        both = ("--client", "all", "--with-build", "--with-goal", "--install")
        self.assertIn("Added 5 files", self.cli(*both))
        self.assertEqual(files(self.root), build | goal)
        self.assertIn("Added 0 files", self.cli(*both))
        self.assertIn("Added 0 files", self.cli("--client", "all", "--install"))
        self.assertEqual(files(self.root), build | goal)

    def test_preflight_conflicts_prevent_partial_installs(self):
        for path in (*GOAL_FILES, ".claude/commands/factory-goal.md", ".kiro/skills/Factory-Goal/SKILL.md",
                     ".claude/skills/factory-goal/extra.md", ".agents/skills/factory-goal/agents/extra.yaml"):
            with self.subTest(path=path), TemporaryDirectory() as tmp:
                dest = Path(tmp)
                target = dest / path
                target.parent.mkdir(parents=True)
                target.write_bytes(b"local")
                for flags in [("--goal-only",), ("--with-goal", "--with-build")]:
                    with self.assertRaises(ValueError):
                        skills.main([tmp, "--client", "all", "--install", *flags])
                    self.assertEqual(files(dest), {path: b"local"})

    def test_no_shadowing_links_or_overwrites(self):
        source = self.root / CLIENTS["codex"][1]
        source.parent.mkdir(parents=True)
        source.write_text("another command")
        with self.assertRaisesRegex(ValueError, "shadow"):
            self.cli("--client", "kiro", "--goal-only", "--install")
        original = self.root / "original"
        original.write_text("test")
        source.unlink()
        source.symlink_to(original)
        with self.assertRaises(ValueError):
            self.cli("--client", "codex", "--goal-only", "--install")
        source.unlink()
        os.link(original, source)
        with self.assertRaises(ValueError):
            self.cli("--client", "codex", "--goal-only", "--install")
        self.assertEqual(files(self.root), {"original": b"test", CLIENTS["codex"][1]: b"test"})

    def test_reject_ambiguous_modes_and_scope_combinations(self):
        for args in [("--with-goal", "--scope", "src/main.rs"), ("--goal-only", "--scope", "src/main.rs"),
                     ("--goal-only", "--with-goal", "--client", "all", "--install"),
                     ("--goal-only", "--with-build", "--client", "all", "--install")]:
            with self.subTest(args=args), self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                self.cli(*args)
        self.assertFalse(files(self.root))
