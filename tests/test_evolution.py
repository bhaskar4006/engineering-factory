"""Offline checks on the replay protocol, without downloading research inputs."""
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from random import Random

from benchmarks.evolution.history import Check, History, read
from benchmarks.evolution.ranking import CONTROLS, DENSITY, Project, fit, reorder
from benchmarks.evolution.search import BUDGET, METHODS, START, Evaluator, search
from benchmarks.evolution.study import compare
from tools import lab


def project(cycles):
    return Project(History("sample", tuple(cycles), "fixture"))


def sample():
    rng = Random(123)
    return project([tuple(Check(str(i), rng.randrange(1, 500), rng.random() < 0.19)
                          for i in range(40) if rng.random() > 0.15) for _ in range(96)])


class Replay(unittest.TestCase):
    def test_reference_matches_the_factory_on_complete_inputs(self):
        data = (lab.EXAMPLES / "checks.csv").read_bytes()
        baseline, runs = lab.parse_checks(data)
        history = project([tuple(Check(k, int(ns * 10**9), failed)
                                 for k, (ns, failed) in run.items()) for run in runs])
        result = lab.order_report(data)
        self.assertEqual(result["rule"], history.reference())
        rank = history.ranks(CONTROLS[history.reference()])
        self.assertEqual(result["proposed"], sorted(baseline, key=rank.get))

    def test_fit_ignores_later_outcomes_and_costs(self):
        first = (Check("a", 8, False), Check("b", 3, True))
        second = (Check("x", 1, True), Check("a", 1, True), Check("b", 44, False))
        a, b = (project([first] * 6 + [tail] * 4) for tail in (first, second))
        self.assertEqual(a.stats, b.stats)
        self.assertEqual(a.reference(), b.reference())
        self.assertNotIn("x", b.ranks(DENSITY))
        self.assertNotEqual(a.score(a.ranks(DENSITY)), b.score(b.ranks(DENSITY)))

    def test_stable_unseen_slots_duplicates_and_shared_credit(self):
        cycle = (Check("a", 3, True), Check("new", 1, False),
                 Check("b", 2, True), Check("a", 9, False))
        reordered = reorder(cycle, {"a": 1, "b": 0})
        self.assertEqual(Counter(cycle), Counter(reordered))
        self.assertEqual(reordered, (cycle[2], cycle[1], cycle[0], cycle[3]))
        stats = fit((cycle,), 0)
        self.assertEqual(stats["a"].credit, 0.5)
        self.assertEqual(stats["a"].mean, 6)
        self.assertEqual(sum(v.credit for v in stats.values()), 1)

    def test_groups_and_floor(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "history.csv"
            file.write_text("cycle_id,test_class_name,time,current_failures\n"
                            "z,a,0,0\na,b,0.03,2\nz,c,0.1,0\n", encoding="utf-8")
            a, b = read("fixture", [file], "java").cycles
            self.assertEqual([c.name for c in a], ["a", "c"])
            self.assertEqual(a[0].ns, 1_000_000)
            self.assertTrue(b[0].failed)

    def test_sparse_report_retains_unscored_project_and_cannot_promote(self):
        green = (Check("a", 5, False),)
        red = (Check("b", 2, True),)
        empty = project([green] * 10)
        with self.assertRaisesRegex(ValueError, "no failed"):
            compare([empty], DENSITY, DENSITY)
        mixed = project([green] * 6 + [red] * 4)
        report, headers, rows = compare([empty, mixed], DENSITY, DENSITY)
        self.assertEqual([len(r) for r in rows], [len(headers)] * 2)
        self.assertEqual(report["included_projects"], 1)
        self.assertEqual(report["gate"], "keep")
        self.assertEqual(rows[1][headers.index("singleton_red")], 4)
        self.assertEqual(rows[1][headers.index("two_known_red")], 0)

    def test_equal_search_budgets_distinct_orders_and_reproducibility(self):
        projects = [sample()]
        evaluator = Evaluator(projects)
        for method in METHODS:
            results, repeats = search(evaluator, method, 5)
            self.assertEqual(search(evaluator, method, 5), (results, repeats))
            self.assertEqual([r.rule for r in results[:15]], list(START))
            ranks = {tuple(projects[0].ranks(r.rule).values()) for r in results}
            self.assertEqual(len(ranks), 15 if method == "checkpoint" else BUDGET)
            self.assertLessEqual(min(results).loss, min(results[:15]).loss)
