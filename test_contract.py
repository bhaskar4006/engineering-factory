"""Independent checks for finite-state safety and the two-request database example."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import base64
import csv
import hashlib
import re
import itertools
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import contract as checker
from examples.contracts import replay


EXAMPLES = checker.ROOT / "examples" / "contracts"


def read(name):
    return json.loads((EXAMPLES / (name + ".json")).read_text(encoding="utf-8"))


def switch():
    return {
        "bounds": {"x": 1},
        "initial": {"x": 0},
        "actions": [{"name": "on", "when": {"x": 0}, "set": {"x": 1}},
                    {"name": "off", "when": {"x": 1}, "set": {"x": 0}}],
        "invariants": [{"name": "Range", "sum": ["x"], "max": 1}],
    }


class SafetyModel(unittest.TestCase):
    def test_shortest_counterexample_matches_the_race(self):
        original = read("split")
        result = checker.check(original)
        self.assertEqual(result["status"], "VIOLATED")
        self.assertEqual(result["rule"], "AtMostOnce")
        self.assertEqual(result["trace"], ["A_reads_unused", "B_reads_unused", "A_applies", "B_applies"])
        self.assertEqual(result["state"], {"a": 2, "b": 2, "discounts": 2})
        order = "".join(step[0] for step in result["trace"])
        self.assertEqual(replay.replay(order, False), 2000)
        self.assertEqual(replay.replay(order, True), 2500)
        self.assertEqual(original, read("split"))

    def test_exact_exploration_of_corrected_model(self):
        result = checker.check(read("atomic"))
        self.assertEqual(result["status"], "HOLDS")
        self.assertEqual((result["states"], result["examined"]), (9, 9))
        self.assertFalse(result["unused_actions"])
        self.assertNotIn("trace", result)

    def test_six_schedules_against_two_sqlite_connections(self):
        expected = {"".join(row) for row in itertools.permutations("AABB")}
        self.assertEqual(len(expected), 6)
        self.assertCountEqual(replay.schedules(), expected)
        for order in expected:
            with self.subTest(order=order):
                observed = replay.replay(order, False)
                self.assertEqual(observed, 2500 if order in ("AABB", "BBAA") else 2000)
                self.assertEqual(replay.replay(order, True), 2500)
        with self.assertRaises(ValueError):
            replay.replay("AB", True)

    def test_both_atomic_guards_matter(self):
        for index in [4, 5]:
            model = read("atomic")
            del model["actions"][index]["when"]["discounts"]
            self.assertEqual(checker.check(model)["status"], "VIOLATED")

    def test_initial_violation_has_no_steps(self):
        m = switch()
        m["invariants"][0]["min"] = 1
        x = checker.check(m)
        self.assertEqual((x["status"], x["trace"], x["transitions"]), ("VIOLATED", [], 0))

    def test_breadth_first_prefers_short_witness(self):
        m = switch()
        m["bounds"]["x"] = 2
        m["actions"][1] = {"name": "slow", "when": {"x": 1}, "set": {"x": 2}}
        m["actions"].append({"name": "fast", "when": {}, "set": {"x": 2}})
        self.assertEqual(checker.check(m)["trace"], ["fast"])

    def test_terminal_outcome_is_distinct_from_liveness(self):
        m = switch()
        m["actions"].pop()
        x = checker.check(m)
        self.assertEqual((x["status"], x["terminal_states"]), ("HOLDS", 1))

    def test_cycles_are_checked_once_and_self_loops_terminate(self):
        m = switch()
        m["actions"].append({"name": "noop", "when": {"x": 0}, "set": {"x": 0}})
        x = checker.check(m, 2)
        self.assertEqual((x["status"], x["examined"], x["transitions"]), ("HOLDS", 2, 3))

    def test_budget_does_not_silently_prune(self):
        for budget in [1, 2, 3, 8]:
            self.assertEqual(checker.check(read("atomic"), budget)["status"], "INCONCLUSIVE")
        with patch.object(checker, "MAX_STEPS", 1):
            self.assertEqual(checker.check(switch())["status"], "INCONCLUSIVE")
        for budget in (0, -1, 50001, False, "2", 1.5):
            with self.assertRaises(ValueError):
                checker.check(switch(), budget)

    def test_a_known_violation_beats_incomplete_success(self):
        m = switch()
        m["invariants"][0]["max"] = 0
        m["actions"].insert(0, {"name": "bad_bound", "when": {}, "add": {"x": -1}})
        self.assertEqual(checker.check(m)["status"], "VIOLATED")

    def test_transition_budget_cannot_hide_a_reached_failure(self):
        model = switch()
        model["invariants"][0]["max"] = 0
        model["actions"].append({"name": "wait", "when": {"x": 0}, "set": {"x": 0}})
        with patch.object(checker, "MAX_STEPS", 1):
            result = checker.check(model)
        self.assertEqual(result["status"], "VIOLATED")
        self.assertEqual(result["trace"], ["on"])
        self.assertEqual(result["transitions"], 1)

    def test_state_budget_still_checks_an_observed_successor(self):
        model = switch()
        model["invariants"][0]["max"] = 0
        result = checker.check(model, max_states=1)
        self.assertEqual(result["status"], "VIOLATED")
        self.assertEqual(result["trace"], ["on"])
        self.assertEqual(result["states"], 1)
        self.assertEqual(result["examined"], 2)
        self.assertEqual(result["state"], {"x": 1})

    def test_no_silent_overflow_or_underflow(self):
        for delta in (-1, 1):
            m = switch()
            m["actions"].append({"name": "bad_bound", "when": {}, "add": {"x": delta}})
            self.assertEqual(checker.check(m)["status"], "INCONCLUSIVE")

    def test_no_vacuous_green_light(self):
        m = switch()
        m["actions"][0]["set"]["x"] = 0
        x = checker.check(m)
        self.assertEqual((x["status"], x["unused_actions"]), ("INCONCLUSIVE", ["off"]))
        m["actions"].pop()
        self.assertEqual(checker.check(m)["status"], "INCONCLUSIVE")

    def test_conservation_of_stock_and_sales(self):
        m = dict(bounds=dict(left=3, sold=3), initial=dict(left=3, sold=0),
                 actions=[dict(name=f"buy{i}", when=dict(left=i), add=dict(left=-1, sold=1))
                          for i in (1, 2, 3)],
                 invariants=[dict(name="Stock", sum=["sold", "left"], min=3, max=3)])
        self.assertEqual(checker.check(m)["status"], "HOLDS")
        del m["actions"][1]["add"]["sold"]
        self.assertEqual(checker.check(m)["trace"], ["buy3", "buy2"])

    def test_small_model_results_match_independent_enumeration(self):
        # Enumerate all total functions over a three-state set with one starting state.
        for edges in itertools.product(range(3), repeat=3):
            for start in range(3):
                for limit in range(3):
                    history = [start]
                    while edges[history[-1]] not in history:
                        history.append(edges[history[-1]])
                    bad = next((i for i, n in enumerate(history) if n > limit), None)
                    m = dict(bounds=dict(x=2), initial=dict(x=start),
                             actions=[dict(name="from"+str(i), when=dict(x=i), set=dict(x=n))
                                      for i, n in enumerate(edges)],
                             invariants=[dict(name="Bound", sum=["x"], max=limit)])
                    actual = checker.check(m)
                    if bad is not None:
                        self.assertEqual((actual["status"], len(actual["trace"])), ("VIOLATED", bad))
                    else:
                        self.assertEqual(actual["status"], "HOLDS" if len(history) == 3 else "INCONCLUSIVE")

    def test_invalid_model_fields_stay_data(self):
        invalid = [
            dict(unknown=True), dict(bounds={"x": False}), dict(initial={"x": True}),
            dict(initial={}), dict(actions=[]), dict(invariants=[]), dict(initial={"x": 3}),
            dict(initial={"x": 1.0}), dict(bounds={"x": -1}), dict(initial={"x": "exec(0)"}),
        ]
        for fields in invalid:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                checker.check(switch() | fields)
        for field, rows in [
            ("actions", [dict(name="off"), dict(when={"unknown": 1}), dict(add={"x": 1}),
                         dict(condition="x < 3"), dict(set={}), dict(set={"x": -1})]),
            ("invariants", [dict(sum=["x", "x"]), dict(sum=[]), dict(sum=["other"]),
                            dict(min=2, max=1), dict(max=False), dict(expression="x<1")]),
        ]:
            for row in rows:
                m = deepcopy(switch())
                m[field][0].update(row)
                with self.subTest(row=row), self.assertRaises(ValueError):
                    checker.check(m)

    def test_file_boundary_rejects_duplicate_keys_and_links(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "model.json"
            for raw in [b'{"x":1, "x":2}', b'{"a":{"b":3,"b":4}}', b"x" * 65537, b"\xff"]:
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    checker.read_model(path)
            path.write_text("{}")
            link = path.with_name("link.json")
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                checker.read_model(link)

    def test_cli_distinguishes_success_failure_and_missing_evidence(self):
        for name, options, code in [("split", [], 1), ("atomic", [], 0),
                                    ("atomic", ["--max-states", "1"], 2)]:
            buf = StringIO()
            with redirect_stdout(buf):
                self.assertEqual(checker.main(["check", str(EXAMPLES / (name + ".json")), "--json", *options]), code)
            self.assertEqual(len(json.loads(buf.getvalue())["model_sha256"]), 64)
        with redirect_stdout(StringIO()):
            self.assertEqual(checker.main(["demo"]), 0)
        with redirect_stderr(StringIO()):
            self.assertEqual(checker.main(["check", str(EXAMPLES / "missing.json")]), 2)


class Exercise(unittest.TestCase):
    def test_offline_exercise_pins_its_only_script(self):
        page = (EXAMPLES / "index.html").read_text(encoding="utf-8")
        js, = re.findall(r"<script>(.*?)</script>", page, re.S)
        digest = base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
        for token in ("default-src 'none'", "form-action 'none'", "base-uri 'none'",
                      f"script-src 'sha256-{digest}'"):
            self.assertIn(token, page)
        self.assertEqual(page.count("<script"), 1)
        self.assertNotRegex(page, r' (?:href|src|action)=|fetch\(|XMLHttpRequest|localStorage|innerHTML')
        ids = re.findall(r' id="([^"]+)"', page)
        self.assertEqual(len(ids), len(set(ids)))
        orders = re.findall(r'<option(?: selected)?>([AB]+)</option>', page)
        self.assertEqual(orders, list(replay.schedules()))
        for order in orders:
            for mode in ("split", "atomic", "off"):
                self.assertIn(order + "-" + mode, ids)


class ReviewedRules(unittest.TestCase):
    def setUp(self):
        self.ref = EXAMPLES / "rules.json"
        self.pin = "23e742f6840944c890b47754efd486f25018eeddb055c0669ee5886792714413"
        self.model = EXAMPLES / "atomic.json"

    def test_reference_fingerprint_and_replay(self):
        buf = StringIO()
        with redirect_stdout(buf):
            self.assertEqual(checker.main(["fingerprint", str(self.ref)]), 0)
        self.assertEqual(buf.getvalue().strip(), self.pin)
        result = checker.verify(self.model, 25, self.ref, self.pin)
        self.assertEqual((result["status"], result["cases_checked"], result["cases_required"]),
                         ("HOLDS", 8, 8))
        self.assertEqual(result["reference_sha256"], self.pin)
        self.assertNotEqual(result["model_sha256"], self.pin)
        incomplete = checker.verify(self.model, 2, self.ref, self.pin)
        self.assertEqual((incomplete["status"], incomplete["cases_checked"]), ("INCONCLUSIVE", 0))
        broken = checker.verify(EXAMPLES / "split.json", 25, self.ref, self.pin)
        self.assertEqual((broken["status"], broken["cases_checked"]), ("VIOLATED", 0))
        self.assertEqual(len(broken["trace"]), 4)

    def test_detached_checks_carry_an_exploratory_label(self):
        self.assertEqual(checker.verify(self.model, 25)["target"], "exploratory")
        self.assertEqual(checker.verify(self.model, 25, self.ref, self.pin)["target"], "digest-matched")

    def test_required_examples_cover_both_callers_and_all_orders(self):
        data = read("rules")
        self.assertEqual([case["name"] for case in data["cases"][:2]], ["ValidA", "ValidB"])
        self.assertEqual([case["name"] for case in data["cases"][2:]], list(replay.schedules()))
        for case in data["cases"][2:]:
            order = "".join(s[0] * (2 if s.endswith("_skips_used") else 1) for s in case["steps"])
            self.assertEqual(order, case["name"])
            self.assertEqual(case["expect"], {"a": 2, "b": 2, "discounts": 1})

    def test_removing_any_required_operation_prevents_success(self):
        model = read("atomic")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "candidate.json"
            for action in model["actions"]:
                changed = dict(model, actions=[a for a in model["actions"] if a != action])
                path.write_text(json.dumps(changed))
                with self.subTest(action=action["name"]):
                    result = checker.verify(path, 25, self.ref, self.pin)
                    self.assertIn(result["status"], ("VIOLATED", "INCONCLUSIVE"))
                    if action["name"].endswith(("skips_used", "sees_existing")):
                        self.assertEqual(checker.check(changed)["status"], "HOLDS")
                        self.assertIn("case", result)

    def test_checker_matches_independent_mutation_table(self):
        table = checker.ROOT / "benchmarks" / "contract_mutations.csv"
        with table.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 62)
        self.assertEqual(len({tuple(row.values())[:-1] for row in rows}), 62)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "proposal.json"
            for row in rows:
                with self.subTest(row=row):
                    altered = read("atomic")
                    actions = altered["actions"]
                    action = next(a for a in actions if a["name"] == row["action"])
                    operation = row["operation"]
                    if operation == "omit":
                        actions.remove(action)
                    elif operation == "drop":
                        del action["add"]
                    else:
                        self.assertIn(operation, ("add", "when", "set"))
                        action[operation][row["variable"]] = int(row["value"])
                    path.write_text(json.dumps(altered), encoding="utf-8")
                    result = checker.verify(path, 25, self.ref, self.pin)
                    if result["status"] == "VIOLATED":
                        category = "example" if "case" in result else "safety"
                    else:
                        category = result["status"].lower()
                    self.assertEqual(category, row["result"])

    def test_do_not_let_a_proposal_move_the_goal(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "changed.json"
            for field in ("bounds", "initial", "invariants"):
                candidate = read("atomic")
                if field == "invariants":
                    candidate[field][0]["max"] = 2
                elif field == "bounds":
                    candidate[field]["discounts"] = 3
                else:
                    candidate[field]["a"] = 1
                path.write_text(json.dumps(candidate))
                with self.subTest(field=field), self.assertRaisesRegex(ValueError, "changes reviewed"):
                    checker.verify(path, 99, self.ref, self.pin)
            path.write_bytes(self.ref.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                checker.verify(self.model, 25, path, self.pin)

    def test_at_most_once_is_insufficient_for_a_real_discount(self):
        candidate = read("atomic")
        candidate["actions"] = [dict(name="A_reads_unused", when=dict(a=0), set=dict(a=1)),
                                dict(name="A_applies", when=dict(a=1), set=dict(a=2))]
        self.assertEqual(checker.check(candidate)["status"], "HOLDS")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "zero.json"
            path.write_text(json.dumps(candidate))
            result = checker.verify(path, 25, self.ref, self.pin)
        self.assertEqual((result["status"], result["case"]), ("VIOLATED", "ValidA"))
        self.assertIn("Wrong final values", result["reason"])

    def test_case_replay_rejects_missing_or_disabled_action(self):
        for action in ["missing", "A_applies"]:
            case = dict(steps=[action], expect={"discounts": 0})
            self.assertIn("disabled", checker.replay_case(read("atomic"), case))

    def test_malformed_examples_never_count_as_evidence(self):
        for change in [dict(steps=[]), dict(steps=[1]), dict(steps=["A"] * 129),
                       dict(expect={}), dict(expect={"a": True}), dict(expect={"a": 3}),
                       dict(expect={"z": 1}), dict(name="ValidB"), dict(extra=True)]:
            data = read("rules")
            data["cases"][0].update(change)
            with self.subTest(change=change), TemporaryDirectory() as folder:
                path = Path(folder) / "rules.json"
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    checker.verify(self.model, 25, path, checker.read_model(path)[1])

    def test_cli_requires_both_parts_of_the_pin(self):
        base = ["check", str(self.model), "--json"]
        for args in [["--against", str(self.ref)], ["--digest", self.pin],
                     ["--against", str(self.ref), "--digest", "0" * 64]]:
            with self.subTest(args=args), redirect_stderr(StringIO()):
                self.assertEqual(checker.main(base + args), 2)
        result = StringIO()
        with redirect_stdout(result):
            self.assertEqual(checker.main(base + ["--against", str(self.ref), "--digest", self.pin]), 0)
        self.assertEqual(json.loads(result.getvalue())["cases_checked"], 8)


if __name__ == "__main__":
    unittest.main()
