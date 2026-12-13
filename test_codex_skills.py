"""Offline checks for the explicit, repository-scoped Codex skills. No model or CLI needed."""
from pathlib import Path
import json
import re
import unittest

ROOT = Path(__file__).resolve().parent
SKILLS = ROOT / ".agents" / "skills"
TASKS = {"build", "design", "grill", "map", "monitor", "research", "review"}


def definition(task):
    return (SKILLS / f"factory-{task}" / "SKILL.md").read_text(encoding="utf-8")


class CodexSkills(unittest.TestCase):
    def test_native_layout_manual_only(self):
        expected = {"factory-" + task for task in TASKS}
        self.assertEqual({p.name for p in SKILLS.glob("factory-*")}, expected)
        for task in TASKS:
            with self.subTest(task=task):
                folder = SKILLS / f"factory-{task}"
                self.assertFalse(folder.is_symlink())
                files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
                self.assertEqual(files, {"SKILL.md", "agents/openai.yaml"})
                self.assertFalse(any(p.is_symlink() for p in folder.rglob("*")))
                self.assertRegex(definition(task), rf"\A---\nname: factory-{task}\ndescription: [^:\n]+\n---\n")
                self.assertEqual((folder / "agents/openai.yaml").read_text(encoding="utf-8").strip(),
                                 "policy:\n  allow_implicit_invocation: false")

    def test_all_seven_have_explicit_documented_inputs(self):
        guide = (ROOT / "docs/codex.md").read_text(encoding="utf-8")
        index = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for task in TASKS:
            with self.subTest(task=task):
                doc = definition(task)
                for text in (doc, guide, index):
                    self.assertIn(f"$factory-{task} ", text)
                self.assertEqual(set(re.findall(r"\$factory-([a-z]+)", doc)), {task})
                self.assertIn("only on a direct human request", doc)
                if task not in {"build", "grill"}:
                    self.assertIn("Work read-only", doc)

    def test_no_preprocessing_permission_grants_or_chaining(self):
        index = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for text in [index, *(definition(task) for task in TASKS)]:
            self.assertNotRegex(text, r"!\x60|\x60\x60\x60!|\$\(|\$\{|\$ARGUMENTS|(?:^|\s)@\S")
            self.assertNotRegex(text, r"(?m)^(agent|hooks|context|allowed-tools|shell|tools):")
            self.assertNotIn("--dangerously", text)
            self.assertNotIn("--approve", text)
        for phrase in ("Never chain skills", "Never approve or decide eligibility", "self-review",
                       "withheld checks", "Never interpolate raw input"):
            self.assertIn(phrase, index)

    def test_directory_boundaries_and_run_ids(self):
        for task, prefix, suffix, limit in (
            ("map", "reports/", "", 40), ("build", "", "", 40),
            ("review", "runs/", "/evidence", 64), ("monitor", "reports/", "", 64)
        ):
            with self.subTest(task=task):
                pattern, = re.findall(r"\x60(\^.*?\$)\x60", definition(task))
                for value in ("a", "hello-01", "a" * limit):
                    self.assertRegex(prefix + value + suffix, pattern)
                for bad in ("", ".", "..", "../x", "1", "A", "x/y", ".env", "a" * (limit + 1),
                            "x&&echo", "x extra", "x\nextra", "/etc/passwd", "x;echo"):
                    self.assertIsNone(re.fullmatch(pattern, prefix + bad + suffix))
                self.assertIsNone(re.fullmatch(pattern, prefix + "a" + suffix + "/other"))

    def test_requirements_and_design_cannot_create_approval(self):
        grill = definition("grill")
        for word in ("Use no tools or files", "one critical question", "Facts", "Decisions", "Unknowns",
                     "independent", "counterexample", "Blocked", "Carry forward", "80 words"):
            self.assertIn(word, grill)
        design = definition("design")
        for word in ("draft", "unresolved", "Never copy", "rollback", "staging", "preserved"):
            self.assertIn(word, design)
        self.assertEqual(re.findall(r"[\w/-]+\.json", design), ["examples/design.json"])

    def test_map_monitor_and_research_respect_input_limits(self):
        for task, files in [("map", ["context.json"]), ("monitor", ["state.json", "summary.json"])]:
            self.assertEqual(re.findall(r"[\w-]+\.json", definition(task)), files)
        for field in ("revision", "role_map", "dependencies_omitted", "consumers_omitted", "synthetic"):
            self.assertIn(f"`{field}`", definition("map"))
        self.assertIn("Never open a second file", definition("map"))
        self.assertIn("start a watcher or schedule a task", definition("monitor"))
        research = definition("research")
        for reference in re.findall(r"docs/[\w-]+\.md", research):
            self.assertTrue((ROOT / reference).is_file())
        for word in ("baseline", "holdout", "budget", "stop condition", "rollback"):
            self.assertIn(word, research)

    def test_candidate_has_one_destination_and_no_authority(self):
        task = definition("build")
        policy = json.loads((ROOT / "pilot.json").read_text(encoding="utf-8"))
        module, = policy["editable"]
        self.assertIn(module, policy["files"])
        self.assertIn("runs/hello-01/candidate/" + module, (ROOT / "docs/codex.md").read_text(encoding="utf-8"))
        for phrase in ("private RUN-ID reviewed", "Never supply a missing confirmation", "link-free",
                       "independent human review", "distinct owner and reviewer", "one writer",
                       "runs/RUN-ID/candidate/EDITABLE-PATH", "Never replace a file", "single add-file edit",
                       "verification pending", "Do not run it", "Never grant approval"):
            self.assertIn(phrase, task)
        self.assertEqual(task.count("python3 factory.py"), 2)
        self.assertNotIn("review.py", task)

    def test_independent_review_is_a_human_requested_consultation(self):
        task = definition("review")
        for phrase in ("direct human request", "Never run automatically", "self-review", "through a hook",
                       "fresh session independent", "Never decide eligibility", "Stop at the evidence report",
                       "Read only `evidence.json` and `change.diff`", "evidence or a justified N/A",
                       "design", "alternative", "complexity", "memory", "latency", "p95", "p99",
                       "concurrency", "ordering", "fault tolerance", "exceptions", "best practices",
                       "local testing", "integrated testing", "python3 review.py demo", "docs/review.md",
                       "Do not run or open them"):
            self.assertIn(phrase.lower(), task.lower())
        self.assertFalse(any("review.py" in definition(t) for t in TASKS - {"review"}))


if __name__ == "__main__":
    unittest.main()
