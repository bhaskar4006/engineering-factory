"""Project setup, Kiro and selected-file contracts. Offline with synthetic projects."""
import base64
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import skills


ROOT = skills.ROOT
COUNT = {"codex": 6, "claude": 6, "kiro": 4, "all": 16}
PORTABLE = {"grill", "research", "design"}
STANDALONE = PORTABLE | {"build", "map", "review", "monitor"}
ALL = STANDALONE | {"goal"}


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class Install(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.project = self.base / "My Java service"
        self.project.mkdir()
        for name in ("AGENTS.md", "CLAUDE.md", ".claude/settings.json", ".claude/skills/mine/SKILL.md",
                     ".codex/config.toml", ".kiro/steering/team.md", ".kiro/specs/delivery/tasks.md",
                     ".kiro/settings/mcp.json", ".kiro/hooks/original.kiro.hook", ".git/hooks/pre-commit",
                     "src/App.java", "pom.xml", ".env"):
            self.put(name)

    def put(self, name, content=b"untouched"):
        p = self.project / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
        return p

    def cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable, "-IB", str(ROOT / "skills.py"), str(self.project), *args],
                              capture_output=True, text=True, cwd=self.base, timeout=10)
        self.assertEqual(proc.returncode == 0, ok, proc.stdout + proc.stderr)
        self.assertNotIn("untouched", proc.stdout + proc.stderr)
        return proc.stdout + proc.stderr

    def test_preview_install_and_repeat_preserve_existing_project(self):
        original = snapshot(self.project)
        self.assertIn("Preview only", self.cli("--client", "all"))
        self.assertEqual(snapshot(self.project), original)
        self.assertIn("Added 16 files", self.cli("--client", "all", "--install"))
        files = {s: (ROOT / s).read_bytes() for s in skills.members("all")}
        self.assertEqual(snapshot(self.project), original | files)
        self.assertIn("Added 0 files", self.cli("--client", "all", "--install"))
        self.assertEqual(snapshot(self.project), original | files)
        self.assertTrue(all("settings" not in n and "/hooks/" not in n for n in files))
        self.assertFalse((self.project / "docs").exists())

    def test_each_client_can_stand_alone(self):
        for client, n in COUNT.items():
            dest = self.base / client
            dest.mkdir()
            choices = skills.plan(dest, client)
            self.assertEqual(len(choices), n)
            self.assertEqual({Path(s).parent.name[8:] for s in choices if s.endswith("SKILL.md")}, PORTABLE)
            skills.install(dest, choices)
            self.assertEqual(snapshot(dest), choices)
            self.assertEqual(skills.plan(dest, client), {})

    def test_conflicts_are_checked_before_first_write(self):
        for file in (".kiro/agents/factory-guide.json", ".kiro/agents/factory-guide.md",
                     ".claude/commands/factory-grill.md", ".claude/skills/factory-design/custom.txt",
                     ".agents/skills/factory-research/agents/openai.yaml",
                     ".agents/skills/factory-research/SKILL.md", ".kiro/skills/Factory-design/SKILL.md"):
            with self.subTest(file=file), TemporaryDirectory() as d:
                dest = Path(d)
                conflict = dest / file
                conflict.parent.mkdir(parents=True)
                conflict.write_text("local")
                with self.assertRaises(ValueError):
                    skills.main([str(dest), "--client", "all", "--install"])
                self.assertEqual(snapshot(dest), {file: b"local"})

    def test_kiro_does_not_shadow_unrelated_codex_skills(self):
        self.put(".agents/skills/factory-research/SKILL.md")
        self.assertIn("shadow", self.cli("--client", "kiro", "--install", ok=False))
        self.assertFalse((self.project / ".kiro/skills").exists())

    def test_linked_settings_and_shared_files_are_rejected(self):
        outside = self.base / "other"
        outside.mkdir()
        (self.project / ".agents").symlink_to(outside, target_is_directory=True)
        self.cli("--client", "codex", "--install", ok=False)
        self.assertEqual(snapshot(outside), {})
        os.link(self.project / "AGENTS.md", self.put(".kiro/agents/placeholder").parent / "factory-guide.json")
        self.cli("--client", "kiro", "--install", ok=False)
        self.assertFalse((self.project / ".kiro/skills").exists())
        alias = self.base / "alias"
        alias.symlink_to(self.project, target_is_directory=True)
        for path in [alias, self.project / ".git", Path.home(), Path("/")]:
            with self.assertRaises(ValueError):
                skills.project(path)

    def test_exclusive_write_conflict_leaves_other_files_untouched(self):
        additions = skills.plan(self.project, "all")
        before = snapshot(self.project)
        race = self.put(next(reversed(additions)), b"new local changes")
        with self.assertRaises(FileExistsError):
            skills.install(self.project, additions)
        self.assertEqual(snapshot(self.project), before | {race.relative_to(self.project).as_posix(): race.read_bytes()})
        self.assertFalse((self.project / ".agents").exists())

    def test_scope_works_on_native_files_without_printing_contents(self):
        names = ["src/App.java", "pom.xml", "infra/stack.ts"]
        self.put(names[-1])
        before = snapshot(self.project)
        self.assertIn("files " + " ".join(names) + " -- YOUR QUESTION", self.cli("--scope", *names))
        self.assertEqual(before, snapshot(self.project))
        for name in ["build.gradle.kts", "handler.go", "main.tf", "lib.rs", "src/Handler.cs",
                     "template.yaml", "workflow.json", "module/Service.kt", "test_orders.py"]:
            self.put(name)
            with redirect_stdout(StringIO()):
                skills.scope(self.project, [name])

    def test_scope_rejects_invalid_or_excessive_files(self):
        self.put("stack.yaml", b"x" * (skills.LIMIT + 1))
        self.put("hello", b"\xff\xfe")
        self.put("empty", b"")
        self.put("binary", b"\x00")
        (self.project / "src/link").symlink_to(self.project / "pom.xml")
        os.link(self.put("original"), self.project / "shared")
        for name in ["../path", "pom.xml\n", ".env", ".aws/config", "src/link", "src", "src/../pom.xml",
                     "missing", "*.java", str(self.project / "pom.xml"), "stack.yaml", "hello", "empty", "binary",
                     "shared", "terraform.tfstate", "x;echo", "x y", "credentials.json", "token.yaml"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                skills.scope(self.project, [name])
        for names in [[], ["pom.xml"] * 2, ["pom.xml", "src/App.java", "AGENTS.md", "CLAUDE.md"]]:
            with self.assertRaises(ValueError):
                skills.scope(self.project, names)

    def test_preview_does_not_use_a_shell_or_run_application_code(self):
        with patch.object(subprocess, "run", side_effect=AssertionError), redirect_stdout(StringIO()):
            skills.main([str(self.project), "--client", "kiro"])
            skills.scope(self.project, ["src/App.java"])


class SkillContracts(unittest.TestCase):
    def test_kiro_definitions(self):
        base = ROOT / ".kiro/skills"
        self.assertEqual({f.name for f in base.iterdir()}, {"factory-" + name for name in ALL})
        for name in ALL:
            slug = "factory-" + name
            doc = (base / slug / "SKILL.md").read_text()
            self.assertRegex(doc, rf"\A---\nname: {slug}\ndescription: Only when a person explicitly selects /{slug} [^:\n]+\n---\n")
            self.assertIn("If loaded automatically", doc)
            self.assertIn("only on a direct human request", doc)
            self.assertIn("do nothing", doc)
            if name in STANDALONE:
                self.assertIn("Never write", doc)
            else:
                self.assertIn("## Work in parallel", doc)
                self.assertIn("## Combine the evidence", doc)
            self.assertNotRegex(doc, r"\$ARGUMENTS|\$\{|!\x60|\$factory-|(?m:^hooks:)|Claude|Codex")
            self.assertEqual(set(re.findall(r"/factory-([a-z]+)", doc)), {name})
            if name == "build":
                self.assertIn("Never create a file", doc)
            if name == "review":
                self.assertIn("Never run automatically", doc)
                self.assertIn("Never decide eligibility", doc)

    def test_kiro_guide_has_only_selected_skills_and_no_auto_grants(self):
        agent = json.loads((ROOT / ".kiro/agents/factory-guide.json").read_text())
        self.assertEqual(set(agent), {"name", "description", "prompt", "tools", "includeMcpJson",
                                      "includePowers", "resources", "permissions"})
        self.assertEqual(agent["name"], "factory-guide")
        self.assertEqual(agent["tools"], ["read_file", "disclose_context"])
        self.assertFalse(agent["includeMcpJson"] or agent["includePowers"])
        self.assertEqual({r["capability"]: r["effect"] for r in agent["permissions"]["rules"]},
                         {"fs_read": "ask", "skill": "ask", "context": "ask"})
        self.assertTrue(all(r["effect"] == "ask" for r in agent["permissions"]["rules"]))
        self.assertEqual(set(agent["resources"]), {"skill://.kiro/skills/factory-" + n + "/SKILL.md"
                                                    for n in PORTABLE})

    def test_three_clients_share_a_portable_research_contract(self):
        sections = []
        for client in [".agents", ".claude", ".kiro"]:
            folder = ROOT / client / "skills"
            research = (folder / "factory-research/SKILL.md").read_text()
            for word in ("Question alone", "Use no tools or files", "files PATH", "human-reviewed", "link-free", "24 KiB",
                         "before any read", "Never search", "native test", "baseline", "independent holdout",
                         "stop condition", "rollback", "Java Lambda", "lost writes", "Never invent"):
                self.assertIn(word, research)
            self.assertNotRegex(research, r"docs/|python3|lab\.py|\bpilot\.json\b")
            self.assertEqual(re.search(r"`\^([^`]+)\$`", research)[1], skills.PATH.pattern)
            sections.append(research.split("## Make the answer", 1)[1])
            for text_only in ("factory-grill", "factory-design"):
                self.assertIn("Use no tools or files", (folder / text_only / "SKILL.md").read_text())
        self.assertEqual(len(set(sections)), 1)

    def test_research_budget_is_optional_and_counts_distinct_measurements(self):
        # The shared contract above checks this section is identical across clients.
        research = (ROOT / ".agents/skills/factory-research/SKILL.md").read_text()
        self.assertIn("By default, compare the baseline with one alternative", research)
        budget = research.split("## Optional experiment budget", 1)[1]
        for phrase in ("in the question", "2 to 40", "Budget 10 options.", "Plan only",
                       "require measurements", "ceil(37 * B / 100)", "4 of 10", "15 of 40",
                       "Exclude the baseline, repeated approaches and retries", "best working candidate",
                       "passes a fresh holdout check", "inconclusive"):
            self.assertIn(phrase, budget)
        agent = (ROOT / ".claude/agents/factory-researcher.md").read_text()
        self.assertIn("follow the skill's optional experiment budget rule", agent)

    def test_java_fixture_scope_and_sam_fragment(self):
        names = ["examples/java-sqs/" + path for path in ("RetryLab.java", "template.yaml")]
        with redirect_stdout(StringIO()):
            skills.scope(ROOT, names)
        mapping = (ROOT / names[1]).read_text()
        self.assertRegex(mapping, r"FunctionResponseTypes:\s+- ReportBatchItemFailures")
        self.assertIn("Type: SQS", mapping)
        self.assertNotIn("arn:aws", mapping)

    def test_copying_the_preview_block_never_installs(self):
        for name in ("day-one", "kiro"):
            guide = (ROOT / "docs" / (name + ".md")).read_text()
            examples = [block.strip() for block in re.findall(r"```sh\n(.*?)```", guide, re.S)
                        if "skills.py" in block]
            self.assertEqual(len(examples), 2)
            self.assertNotIn("--install", examples[0])
            self.assertEqual(examples[1], examples[0] + " --install")

    def test_interactive_example_and_guides_use_the_same_reviewed_inputs(self):
        page = (ROOT / "examples/java-sqs/index.html").read_text()
        script, = re.findall(r"<script>(.*?)</script>", page, re.S)
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn("default-src 'none'", page)
        self.assertIn("script-src 'sha256-" + digest + "'", page)
        self.assertNotRegex(page, r"(?i)https?://|fetch\(|XMLHttpRequest|localStorage|sessionStorage")
        prompt, = re.findall(r"prefix \+ '(factory-research files [^']+)'", script)
        files, question = prompt.split(" -- ")
        self.assertTrue(question.strip())
        with redirect_stdout(StringIO()):
            skills.scope(ROOT, files.split()[2:])
        for name, symbol in (("claude-code", "/"), ("kiro", "/"), ("codex", "$")):
            self.assertIn(symbol + prompt, (ROOT / "examples/java-sqs/README.md").read_text())
            self.assertIn(symbol + prompt, (ROOT / "docs" / (name + ".md")).read_text())
