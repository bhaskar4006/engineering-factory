"""Verify optional project proposals without invoking a model or running project code."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import re
import tempfile
import unittest

import skills


CLIENTS = {"codex": ".agents", "claude": ".claude", "kiro": ".kiro"}


class ProjectBuild(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = Path(folder.name)

    def cli(self, *args):
        capture = StringIO()
        with redirect_stdout(capture):
            skills.main([str(self.project), *args])
        return capture.getvalue()

    def files(self):
        return {p.relative_to(self.project).as_posix(): p.read_bytes()
                for p in self.project.rglob("*") if p.is_file()}

    def test_preview_is_read_only_and_opt_in_is_repeatable(self):
        args = ("--client", "all", "--with-build")
        self.assertIn("ADD  .claude/skills/factory-build/SKILL.md", self.cli(*args))
        self.assertFalse(self.files())
        self.assertIn("Added 16 files", self.cli("--client", "all", "--install"))
        first = self.files()
        self.assertFalse(any("build" in name for name in first))
        self.assertIn("Added 5 files", self.cli(*args, "--install"))
        updated = self.files()
        self.assertEqual(len(updated), 21)
        self.assertEqual({file: updated[file] for file in first}, first)
        self.assertIn("Added 0 files", self.cli(*args, "--install"))
        self.assertEqual(updated, self.files())
        self.assertFalse(any("candidate-writer" in name for name in updated))

    def test_standalone_clients_preserve_selected_file_contract_only(self):
        for client, path in CLIENTS.items():
            with self.subTest(client=client):
                plan = skills.plan(self.project, client, with_build=True)
                self.assertEqual(len(plan), {"claude": 8, "codex": 8, "kiro": 5}[client])
                self.assertTrue(all(name.startswith(path + "/") for name in plan))
                file = f"{path}/skills/factory-build/SKILL.md"
                installed = plan[file].decode()
                original = (skills.ROOT / file).read_text(encoding="utf8")
                section = original.split("## Project proposal\n", 1)[1].split("## Factory run\n", 1)[0]
                self.assertEqual(installed.split("## Project proposal\n", 1)[1].strip(), section.strip())
                self.assertNotRegex(installed, r"RUN-ID|factory-candidate-writer|\bruns/|Python|\.py\b|--approve")
                command = "$" if client == "codex" else "/"
                self.assertIn(command + "factory-build files PATH [PATH] [PATH] -- GOAL", installed)
                self.assertIn("`" + skills.PATH.pattern + "`", installed)
                for rule in ("only on a direct human request", "Work read-only", "before any read",
                             "one to three distinct", "human-reviewed", "link-free", "24 KiB", "Never write",
                             "Never search", "withheld checks", "denied, truncated", "without quoting sensitive values", "unverified proposal in chat only",
                             "project's own language", "native test example", "Never invent commands"):
                    self.assertIn(rule, installed)

    def test_project_guide_uses_one_reviewed_source_and_separates_install(self):
        guide = (skills.ROOT / "docs/project-build.md").read_text(encoding="utf8")
        prompts = re.findall(r"^[/\$]factory-build files (.*)$", guide, re.M)
        self.assertEqual(len(prompts), 2)
        self.assertEqual(prompts[0], prompts[1])
        paths, goal = prompts[0].split(" -- ")
        self.assertEqual(paths, "examples/welcome/handler.go")
        self.assertIn("English", goal)
        with redirect_stdout(StringIO()):
            skills.scope(skills.ROOT, paths.split())
        preview, install = re.findall(r"^python3 -IB skills.py (.*)$", guide, re.M)
        self.assertIn("--with-build", preview)
        self.assertNotIn("--install", preview)
        self.assertEqual(install, preview + " --install")

    def test_invocation_and_tool_boundaries(self):
        plan = skills.plan(self.project, "all", with_build=True)
        worker = plan[".claude/agents/factory-project-builder.md"].decode()
        self.assertEqual(re.findall("^tools: (.*)$", worker, re.M), ["Read"])
        self.assertNotIn("Write", worker)
        claude = plan[".claude/skills/factory-build/SKILL.md"].decode()
        self.assertIn("agent: factory-project-builder\n", claude)
        self.assertIn("disable-model-invocation: true\n", claude)
        self.assertEqual(claude.count("$ARGUMENTS"), 1)
        self.assertIn("allow_implicit_invocation: false",
                      plan[".agents/skills/factory-build/agents/openai.yaml"].decode())
        kiro = plan[".kiro/skills/factory-build/SKILL.md"].decode()
        self.assertIn("If loaded automatically", kiro)
        self.assertIn("Use only `read_file`", kiro)
        self.assertNotIn(b"factory-build", plan[".kiro/agents/factory-guide.json"])

    def test_preflight_rejects_conflicting_workers_and_commands_before_writing(self):
        for collision in (".claude/agents/factory-project-builder.md", ".claude/commands/factory-build.md",
                          ".agents/skills/factory-build/SKILL.md", ".kiro/skills/factory-build/SKILL.md"):
            with self.subTest(collision=collision):
                file = self.project / collision
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b"existing project material")
                before = self.files()
                with self.assertRaises(ValueError):
                    self.cli("--client", "all", "--with-build", "--install")
                self.assertEqual(self.files(), before)
                file.unlink()

    def test_kiro_distinguishes_the_project_copy_from_the_python_runner(self):
        path = ".agents/skills/factory-build/SKILL.md"
        native = self.project / path
        native.parent.mkdir(parents=True)
        native.write_bytes((skills.ROOT / path).read_bytes())
        with self.assertRaisesRegex(ValueError, "shadow"):
            self.cli("--client", "kiro", "--with-build")
        native.write_bytes(skills.plan(self.project, "kiro")[".kiro/skills/factory-research/SKILL.md"])
        with self.assertRaisesRegex(ValueError, "shadow"):
            self.cli("--client", "kiro", "--with-build")
        native.write_bytes(skills.project_content(path))
        self.assertIn("Added 5 files", self.cli("--client", "kiro", "--with-build", "--install"))

    def test_scope_stays_separate_from_install(self):
        (self.project / "Tax.java").write_text("class Tax {}")
        with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
            self.cli("--with-build", "--scope", "Tax.java")
        self.assertEqual(self.files(), {"Tax.java": b"class Tax {}"})
