"""Offline checks for the explicit, repository-scoped Codex skills. No model or CLI needed."""
from pathlib import Path
import json
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".agents" / "skills"
TASKS = {"build", "design", "grill", "map", "monitor", "research", "review"}
COMMANDS = TASKS | {"goal"}


def definition(task):
    return (SKILLS / f"factory-{task}" / "SKILL.md").read_text(encoding="utf-8")


class CodexSkills(unittest.TestCase):
    def test_native_layout_manual_only(self):
        expected = {"factory-" + task for task in COMMANDS}
        self.assertEqual({p.name for p in SKILLS.glob("factory-*")}, expected)
        for task in COMMANDS:
            with self.subTest(task=task):
                folder = SKILLS / f"factory-{task}"
                self.assertFalse(folder.is_symlink())
                files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
                self.assertEqual(files, {"SKILL.md", "agents/openai.yaml"})
                self.assertFalse(any(p.is_symlink() for p in folder.rglob("*")))
                self.assertRegex(definition(task), rf"\A---\nname: factory-{task}\ndescription: [^:\n]+\n---\n")
                self.assertEqual((folder / "agents/openai.yaml").read_text(encoding="utf-8").strip(),
                                 "policy:\n  allow_implicit_invocation: false")

    def test_all_seven_standalone_skills_have_explicit_documented_inputs(self):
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

    def test_coordinator_is_explicit_and_stays_in_the_main_session(self):
        goal = definition("goal")
        index = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("$factory-goal GOAL", index)
        self.assertIn("rules below apply only to these standalone skills", index)
        self.assertEqual(set(re.findall(r"\$factory-([a-z]+)", goal)), {"goal"})
        for phrase in ("$factory-goal GOAL", "only on a direct human request", "top-level Codex",
                       "as a subagent, do nothing", "spawn_agent", "both assignments before waiting",
                       "fork_context", "fork_turns", "wait_agent", "Collect each result separately"):
            self.assertIn(phrase, goal)

    def test_coordinators_share_the_same_bounded_workflow(self):
        marker = "## One goal in this session"
        body = definition("goal").split(marker, 1)[1]
        for client in (".claude", ".kiro"):
            doc = (ROOT / client / "skills/factory-goal/SKILL.md").read_text(encoding="utf-8")
            self.assertEqual(doc.split(marker, 1)[1], body)
            if client == ".kiro":
                self.assertIn("invoke_sub_agent", doc)
                self.assertIn("planning-only factory-guide", doc)
        self.assertLess(body.index("## Work in parallel"), body.index("## Combine the evidence"))
        self.assertLess(body.index("## Combine the evidence"), body.index("## Hand back one result"))
        for phrase in ("two read-only subagents", "Impact and approach", "Tests and failure cases",
                       "one per assignment", "delegate further", "single-session fallback",
                       "Never simulate workers", "Collect both findings before deciding",
                       "Wait for all started workers", "read-only", "only writer", "trusted project",
                       "local checks", "Never weaken tests", "actual workers", "self-review",
                       "commit, push, merge or deploy"):
            self.assertIn(phrase, body)

    def test_goal_assignments_and_authority_depend_on_the_requested_outcome(self):
        # Check the portable instructions, not a particular model's interpretation.
        doc = definition("goal")
        setup, tasks = doc.split("## Work in parallel")
        tasks, decision = tasks.split("## Combine the evidence")
        self.assertIn("project-relative regular file", setup)
        self.assertIn("no parent traversal or links", setup)
        self.assertIn("Never switch branches or share context across projects", setup)
        expected = {
            "Investigate a question": ("alternatives", "propose a test"),
            "Plan a change or release": ("dependencies", "rollback"),
            "Implement and test": ("reversible change", "preserved case"),
            "Assess a saved delivery report": ("intended environment", "customer signals"),
        }
        rows = [line.strip("|").split("|") for line in tasks.splitlines() if line.startswith("|")][2:]
        self.assertEqual([row[0].strip() for row in rows], list(expected))
        for name, approach, cases in rows:
            first, second = expected[name.strip()]
            self.assertIn(first, approach)
            self.assertIn(second, cases)
        self.assertIn("For report assessment read only the supplied report", tasks)
        self.assertIn("Never write, run code or tests", tasks)
        self.assertIn("Investigation, planning and report assessment stay read-only", decision)
        self.assertIn("Saved reports never start a watch or prove live traffic", decision)
        self.assertIn("Only an explicit implementation goal permits edits and test runs", decision)
        self.assertIn("Do not promise progress after the session closes", decision)

    def test_no_preprocessing_permission_grants_or_chaining(self):
        index = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for text in [index, *(definition(task) for task in COMMANDS)]:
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
        self.assertEqual(re.findall(r"[\w-]+\.json", definition("map")), ["context.json"])
        self.assertEqual(set(re.findall(r"[\w-]+\.json", definition("monitor"))),
                         {"state.json", "summary.json", "health.json"})
        for field in ("revision", "role_map", "dependencies_omitted", "consumers_omitted", "synthetic"):
            self.assertIn(f"`{field}`", definition("map"))
        self.assertIn("Never open a second file", definition("map"))
        self.assertIn("start a watcher or schedule a task", definition("monitor"))
        research = definition("research")
        for reference in re.findall(r"docs/[\w-]+\.md", research):
            self.assertTrue((ROOT / reference).is_file())
        for word in ("baseline", "holdout", "budget", "stop condition", "rollback"):
            self.assertIn(word, research)

    def test_monitor_receipt_is_explicit_and_consistent_across_clients(self):
        from tools import canary

        receipt, _ = canary.demo()
        self.assertTrue(receipt["synthetic"])
        self.assertEqual((receipt["verdict"], receipt["signals"]), ("CONCERN", ["p99"]))
        marker = "## Follow one change"
        common = definition("monitor").split(marker, 1)[1]
        for client in (".agents", ".claude", ".kiro"):
            with self.subTest(client=client):
                doc = (ROOT / client / "skills/factory-monitor/SKILL.md").read_text(encoding="utf-8")
                self.assertEqual(doc.split(marker, 1)[1], common)
                pattern, = re.findall(r"\x60(\^.*?\$)\x60", doc)
                for value in ("reports/tour", "runs/batch-1", "reports/tour/health.json",
                              "reports/" + "a" * 64 + "/health.json"):
                    self.assertIsNotNone(re.fullmatch(pattern, value))
                for bad in ("reports/tour/state.json", "reports/tour/anything.json",
                            "runs/batch-1/health.json", "reports/tour/healthXjson",
                            "reports/tour/../health.json", "reports/tour/health.json more",
                            "reports/tour/health.json\n", "reports/tour/health.json/other",
                            "reports/" + "a" * 65 + "/health.json"):
                    self.assertIsNone(re.fullmatch(pattern, bad))
                for term in ("Never open a second file", "standalone receipt", "synthetic",
                             receipt["kind"], "window_end", "expires_at", *canary.EXIT):
                    self.assertIn(term, common)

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
                       "local testing", "integrated testing", "python3 tools/review.py demo", "docs/review.md",
                       "Do not run or open them"):
            self.assertIn(phrase.lower(), task.lower())
        self.assertFalse(any("review.py" in definition(t) for t in TASKS - {"review"}))


if __name__ == "__main__":
    unittest.main()
