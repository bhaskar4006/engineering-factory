"""Offline contracts for goal-led research. No assistant, provider or build tool needed."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from tools import research
import skills


ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "docs/ai-research.md").read_text(encoding="utf-8")
CLIENTS = (".agents", ".claude", ".kiro")


class GoalResearch(unittest.TestCase):
    def test_goal_and_research_install_the_same_optional_stopping_rules(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder)
            skills.install(dest, skills.plan(dest, "all", with_goal=True))
            budgets = set()
            for client in CLIENTS:
                for skill in ("factory-goal", "factory-research"):
                    path = dest / client / "skills" / skill / "SKILL.md"
                    section = path.read_text(encoding="utf-8").split("## Optional experiment budget", 1)[1]
                    budgets.add(section.split("\n## ", 1)[0].strip())
            self.assertEqual(len(budgets), 1)
            budget = budgets.pop()
            for phrase in ("Plan only", "cannot prove convergence", "Stop on first record.",
                           "Stop after K misses.", "After the checkpoint", "resets the count",
                           "Without a leader", "fresh holdout check", "Never tune on the holdout",
                           "cost, score and worst case", "Freeze one finalist", "independent pairs",
                           "No early win", "Keep all required checks"):
                self.assertIn(phrase, budget)

    def test_installed_clients_share_the_same_bounded_exploration(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder)
            skills.install(dest, skills.plan(dest, "all"))
            sections = set()
            for client in CLIENTS:
                doc = (dest / client / "skills/factory-research/SKILL.md").read_text(encoding="utf-8")
                inputs, exploration = doc.split("## Explore a goal", 1)
                common, answer = exploration.split("## Make the answer", 1)
                sections.add(common)
                for rule in ("Use no tools or files", "before any read", "at most once",
                             "Never delegate", "run project code", "use the network"):
                    self.assertIn(rule, inputs, client)
                for rule in ("baseline with one alternative", "native test", "Never invent",
                             "require measurements", "fresh holdout check"):
                    self.assertIn(rule, answer, client)
            self.assertEqual(len(sections), 1)
            section = sections.pop()
            for rule in ("goal without options", "only the question and any files already read",
                         "stack", "constraints", "ask for that fact and stop", "counterexample",
                         "refine it once", "project-specific test", "never counts as a measured trial"):
                self.assertIn(rule, section)

    def test_claude_researcher_still_has_read_only_bounds(self):
        doc = (ROOT / ".claude/agents/factory-researcher.md").read_text(encoding="utf-8")
        self.assertIn("\ntools: Read\n", doc)
        for rule in ("explicit human request", "once each", "counterexample", "refine it once",
                     "unmeasured", "Never fetch, run, write, deploy or approve"):
            self.assertIn(rule, doc)

    def test_both_prompt_forms_share_the_goal_and_approved_files(self):
        prompts = re.findall(r"```text\n([^\n]+)\n```", GUIDE)
        self.assertEqual([s[0] for s in prompts], ["/", "$"])
        self.assertEqual(prompts[0][1:], prompts[1][1:])
        selection, goal = prompts[0].split(" -- ")
        self.assertIn("without losing or duplicating", goal)
        names = selection.split()[2:]
        self.assertEqual(names, ["examples/java-sqs/RetryLab.java", "examples/java-sqs/template.yaml"])
        with redirect_stdout(StringIO()):
            skills.scope(ROOT, names)
        self.assertIn("java " + names[0], GUIDE)

    def test_documented_demo_is_offline_and_extra_proposals_share_a_budget(self):
        self.assertIn("python3 tools/research.py demo", GUIDE)
        self.assertNotIn("--generate", GUIDE)
        self.assertEqual((len(research.RULES), research.MIN_CASES, research.MAX_CASES,
                          research.MAX_EXTRA), (5, 8, 40, 2))
        for name, count in (("train", 14), ("holdout", 12)):
            self.assertEqual(len(research.load_cases(research.SAMPLES / f"{name}.json")), count)
        for text in ("five scheduling rules", "14 simulated builds", "12 fresh builds",
                     "8–40 builds", "two extra proposals total"):
            self.assertIn(text, GUIDE)


if __name__ == "__main__":
    unittest.main()
