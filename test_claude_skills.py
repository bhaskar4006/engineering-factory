"""Offline project-skill contracts. No Claude, provider, network or Docker calls."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import agent
import factory
import parallel
import pipeline


ROOT = Path(__file__).resolve().parent
SKILLS = ROOT / ".claude" / "skills"
AGENTS = ROOT / ".claude" / "agents"
ROUTES = {
    "factory-design": "factory-design-reviewer",
    "factory-build": "factory-candidate-writer",
    "factory-review": "factory-evidence-reviewer",
    "factory-research": "factory-researcher",
    "factory-monitor": "factory-evidence-reviewer",
}


def split_doc(path):
    """Parse this project's flat metadata subset. Use Claude CLI to validate YAML."""
    source = path.read_text(encoding="utf-8")
    opening, header, body = source.split("---\n", 2)
    if opening:
        raise ValueError("frontmatter must be first")
    meta = {}
    for line in header.splitlines():
        key, value = line.split(": ", 1)
        if key in meta or not re.fullmatch("[a-zA-Z-]+", key) or not value.strip():
            raise ValueError("invalid or duplicate metadata")
        meta[key] = value
    return meta, body


def skill(name):
    return split_doc(SKILLS / name / "SKILL.md")


class ProjectSkills(unittest.TestCase):
    def test_five_manual_commands_are_documented(self):
        self.assertEqual({p.parent.name for p in SKILLS.glob("factory-*/SKILL.md")}, set(ROUTES))
        guide = (ROOT / "docs/claude-code.md").read_text(encoding="utf-8")
        index = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
        for name, reviewer in ROUTES.items():
            with self.subTest(skill=name):
                meta, body = skill(name)
                self.assertEqual(meta["name"], name)
                self.assertEqual(meta["disable-model-invocation"], "true")
                self.assertEqual(body.count("$ARGUMENTS"), 1)
                self.assertIn("/" + name, guide)
                self.assertIn("/" + name, index)
                keys = {"name", "description", "argument-hint", "disable-model-invocation",
                        "context", "agent", "background"}
                self.assertEqual(meta["context"], "fork")
                self.assertEqual(meta["agent"], reviewer)
                self.assertEqual(meta["background"], "false")
                self.assertEqual(set(meta), keys)

    def test_only_candidate_writer_has_write_access_and_turns_are_capped(self):
        agents = set(ROUTES.values())
        self.assertEqual({p.stem for p in AGENTS.glob("factory-*.md")}, agents)
        for name in agents:
            meta, body = split_doc(AGENTS / (name + ".md"))
            self.assertEqual(set(meta), {"name", "description", "tools", "maxTurns"})
            self.assertEqual(meta["name"], name)
            self.assertIn("explicitly requested", meta["description"])
            self.assertLessEqual(int(meta["maxTurns"]), 8)
            if name == "factory-candidate-writer":
                self.assertEqual(meta["tools"], "Read, Write")
                self.assertIn("Write at most once", body)
                self.assertIn("Never replace a file", body)
            else:
                self.assertEqual(meta["tools"], "Read")
                self.assertIn("read-only", body)

    def test_no_shell_injection_or_implicit_context_imports(self):
        docs = [ROOT / "CLAUDE.md", *AGENTS.glob("factory-*.md"), *SKILLS.glob("factory-*/SKILL.md")]
        for path in docs:
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertNotRegex(text, r"!`|```!|\$\(|\$\{CLAUDE_|(?:^|\s)@\S")
                self.assertNotRegex(text, r"(?m)^(allowed-tools|hooks|shell|permissionMode|memory):")
                self.assertNotIn("--dangerously-skip-permissions", text)
                self.assertNotIn("--approve", text)

    def test_build_contract_fits_greeter_and_restricts_commands(self):
        meta, text = skill("factory-build")
        self.assertEqual(meta["agent"], "factory-candidate-writer")
        self.assertIn("private RUN-ID reviewed", text)
        self.assertIn("demo RUN-ID", text)
        self.assertIn("link-free", text)
        self.assertIn("Never supply a missing confirmation", text)
        self.assertIn("runs/RUN-ID/candidate/EDITABLE-PATH", text)
        self.assertIn("independent human review", text)
        self.assertIn("Never replace a file", text)
        cfg = factory.policy(ROOT / "pilot.json")
        contract = agent.design(ROOT / "examples/design.json", cfg)
        self.assertEqual(contract["entrypoint"], "src.greeter.greet")
        self.assertEqual(cfg["editable"], [factory.SAMPLE])

    def test_local_command_uses_separate_candidate_and_immutable_baseline(self):
        # Exercise argument handling and evidence writing with a stub verifier.
        source = ROOT / factory.SAMPLE
        previous = source.read_bytes()
        with TemporaryDirectory() as folder:
            dest = Path(folder)
            file = dest / "candidate" / factory.SAMPLE
            file.parent.mkdir(parents=True)
            file.write_text(factory.FIX, encoding="utf-8")
            evidence = dest / "evidence"
            argv = ["factory.py", "check", str(ROOT), str(dest / "candidate"), "--out", str(evidence)]
            with patch.object(sys, "argv", argv), patch.object(factory, "verify", return_value=[]) as check, \
                    patch.object(factory, "model", side_effect=AssertionError), \
                    patch.object(factory, "api", side_effect=AssertionError), redirect_stdout(StringIO()):
                factory.main()
            self.assertEqual(check.call_args.args[2], {factory.SAMPLE: factory.FIX})
            self.assertEqual(source.read_bytes(), previous)
            receipt = json.loads((evidence / "evidence.json").read_text())
            self.assertEqual(receipt["mode"], "local")
            self.assertNotIn("reviews", receipt)
            self.assertIn(factory.SAMPLE, (evidence / "change.diff").read_text())

    def test_snapshot_fields_for_monitor(self):
        state = pipeline.demo()
        self.assertTrue({"mode", "updated", "changes", "target", "errors"} <= set(state))
        self.assertTrue(state["changes"])
        batch = parallel.summary(parallel.demo_jobs(), 2, 0, "demo")
        self.assertEqual([row["status"] for row in batch["tasks"]], ["planned", "planned"])
        body = skill("factory-monitor")[1]
        for file in ["state.json", "summary.json"]:
            self.assertIn(file, body)

    def test_brief_paths_do_not_silently_expand(self):
        for name in ("factory-monitor", "factory-review", "factory-build"):
            body = skill(name)[1]
            pattern = re.search(r"`(\^.*?\$)`", body).group(1)
            value = {"factory-monitor": "reports/tour", "factory-build": "hello-01",
                     "factory-review": "runs/hello-01/evidence"}[name]
            self.assertTrue(re.fullmatch(pattern, value))
            for invalid in ("", "../bad", "bad;echo", "/etc/passwd", "runs/a/../../x",
                            "runs/a b", "runs/.env", value + " extra"):
                self.assertIsNone(re.fullmatch(pattern, invalid))


if __name__ == "__main__":
    unittest.main()
