"""An assistant can preview, install and verify exactly one requested selection."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import skills


class AgentSetup(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.project = Path(home.name).resolve() / "shop with spaces"
        self.project.mkdir()
        (self.project / "AGENTS.md").write_text("Keep our project instructions.\n")

    def snapshot(self):
        return {str(p.relative_to(self.project)): p.read_bytes() if p.is_file() else None
                for p in self.project.rglob("*")}

    def run_json(self, *flags, exit_code=0):
        stream = StringIO()
        with redirect_stdout(stream):
            code = skills.main([str(self.project), *flags, "--json"])
        self.assertEqual(code, exit_code, stream.getvalue())
        result = json.loads(stream.getvalue())
        self.assertEqual(result["schema"], 1)
        return result

    def test_three_clients_can_reuse_an_existing_project(self):
        for client, count in (("codex", 2), ("claude", 1), ("kiro", 1)):
            with self.subTest(client=client):
                flags = ["--client", client, "--goal-only"]
                original = self.snapshot()
                plan = self.run_json(*flags)
                self.assertEqual((plan["action"], plan["status"]), ("preview", "planned"))
                self.assertEqual(plan["project"], str(self.project))
                self.assertEqual(plan["missing"], plan["files"])
                self.assertEqual(len(plan["missing"]), count)
                missing = self.run_json(*flags, "--check", exit_code=1)
                self.assertEqual(missing["status"], "missing")
                self.assertEqual(missing["added"], [])
                self.assertEqual(self.snapshot(), original)
                result = self.run_json(*flags, "--install")
                self.assertEqual(result["status"], "ready")
                self.assertEqual(result["added"], plan["missing"])
                self.assertEqual(result["missing"], [])
                after = self.snapshot()
                self.assertEqual(after["AGENTS.md"], original["AGENTS.md"])
                self.assertEqual(self.run_json(*flags, "--check")["status"], "ready")
                self.assertEqual(self.run_json(*flags, "--install")["added"], [])
                self.assertEqual(self.snapshot(), after)

    def test_checks_match_the_selected_profile(self):
        flags = ["--client", "all", "--with-goal", "--with-build"]
        result = self.run_json(*flags, "--install")
        self.assertEqual(len(result["added"]), 25)
        self.assertEqual(self.run_json(*flags, "--check")["status"], "ready")
        self.assertEqual(self.run_json("--client", "all", "--goal-only", "--check")["status"], "ready")
        policy = ".agents/skills/factory-goal/agents/openai.yaml"
        (self.project / policy).unlink()
        self.assertEqual(self.run_json(*flags, "--check", exit_code=1)["missing"], [policy])
        self.assertFalse((self.project / policy).exists())

    def test_conflict_is_reported_without_disclosing_or_overwriting_content(self):
        path = self.project / ".agents/skills/factory-goal/SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text("private local customization")
        original = self.snapshot()
        for action in ([], ["--install"], ["--check"]):
            for client in ("codex", "kiro", "all"):
                report = self.run_json("--client", client, "--goal-only", *action, exit_code=1)
                self.assertEqual(report["status"], "blocked")
                self.assertNotIn("private local customization", json.dumps(report))
                self.assertEqual(self.snapshot(), original)

    def test_incomplete_install_is_never_reported_as_ready(self):
        with patch.object(skills, "install", return_value=None):
            result = self.run_json("--client", "claude", "--goal-only", "--install", exit_code=1)
        self.assertEqual(result["status"], "blocked")

    def test_check_is_read_only_and_distinct_from_scope(self):
        for args in (["--client", "all", "--check", "--install"], ["--check", "--scope", "AGENTS.md"],
                     ["--scope", "AGENTS.md", "--json"], ["--check"]):
            with self.subTest(args=args), self.assertRaises(SystemExit) as exc, redirect_stderr(StringIO()):
                skills.main([str(self.project), *args])
            self.assertEqual(exc.exception.code, 2)

    def test_installation_path_is_discoverable_from_each_entry_point(self):
        for name in ("README.md", "AGENTS.md", ".claude/CLAUDE.md", "llms.txt", "docs/README.md"):
            body = (skills.ROOT / name).read_text(encoding="utf-8")
            self.assertIn("INSTALL.md", body, name)
            self.assertIn("meta-repo.md", body, name)
        guide = (skills.ROOT / "INSTALL.md").read_text(encoding="utf-8")
        self.assertIn("--goal-only --check --json", guide)
        for name in skills.members("all", goal_only=True):
            self.assertIn(f"]({name})", guide)
        self.assertIn("](../INSTALL.md)", (skills.ROOT / "docs/tutorial.md").read_text(encoding="utf-8"))

    def test_process_exit_status_and_plain_output(self):
        command = [sys.executable, "-IB", str(skills.ROOT / "skills.py"), str(self.project),
                   "--client", "claude", "--goal-only", "--check"]
        for status, word in ((1, "MISSING"), (0, "Verified"), (1, "Setup stopped")):
            check = subprocess.run(command, text=True, capture_output=True, timeout=15)
            self.assertEqual(check.returncode, status)
            self.assertIn(word, check.stdout + check.stderr)
            if word == "MISSING":
                self.run_json("--client", "claude", "--goal-only", "--install")
            if word == "Verified":
                (self.project / ".claude/skills/factory-goal/SKILL.md").write_text("custom")


if __name__ == "__main__":
    unittest.main()
