"""Optional cross-package preflight and local design check integration."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import agent
from tools import catalog
import factory as f
from tools import spec


class SharedChange(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.graph = catalog.load(spec.CATALOG)
        self.data = {k: self.graph[k] for k in ("schema", *catalog.LIMITS)}
        self.doc = spec.read(spec.SAMPLE)
        self.design = spec.read(spec.DESIGN)
        self.paths = ["--design", str(spec.DESIGN), "--catalog", str(spec.CATALOG)]
        self.cfg = f.policy(f.ROOT / "pilot.json") | {"repo": "example/checkout"}
        self.binding = spec.guard(spec.SAMPLE, spec.CATALOG, self.design, self.cfg, "a" * 40)
        self.snap = dict(base="a" * 40, number=1, files={p: (f.ROOT / p).read_text()
                         for p in self.cfg["files"]}, body=f.EXAMPLE)
        self.dest = self.tmp / "run"

    def row(self, name):
        return next(p for p in self.data["packages"] if p["id"] == name)

    def result(self):
        return spec.review(self.doc, self.design, catalog.validate(self.data))

    def cli(self, *args, expected=0):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(spec.main(list(map(str, args))), expected)
        return output.getvalue()

    def test_packet_excludes_people_notes_and_unselected_cases(self):
        result = self.result()
        self.assertEqual(result["decision"], "READY_FOR_PLAN")
        self.assertEqual(result["binding"], self.binding)
        context = result["context"]
        self.assertEqual(context["design"]["preserved"], self.design["cases"][3])
        self.assertEqual(context["design"]["changed"], self.design["cases"][2])
        self.assertNotIn("cases", context["design"])
        for text in (self.doc["reviewed_by"], self.doc["problem"], self.design["rollback"],
                     self.design["owner"], "team-welcome"):
            self.assertNotIn(text, json.dumps(result))
        self.assertLess(len(spec.packet(context)), 16384)
        self.assertEqual([p["id"] for p in context["consumers"] if p["distance"] == 1],
                         ["receipt-view", "welcome-api"])

    def test_init_grill_check_asks_one_and_no_packet_before_resolution(self):
        draft = self.tmp / "draft.json"
        self.cli("init", *self.paths, "--package", "greeter", "--out", draft)
        first = self.cli("grill", draft, *self.paths)
        self.assertEqual(first.strip(), spec.QUESTIONS["problem"])
        self.assertGreater(len(self.cli("grill", draft, *self.paths, "--all").splitlines()), 4)
        self.assertIn("DISCUSS", self.cli("check", draft, *self.paths, "--out", self.dest, expected=1))
        self.assertFalse((self.dest / "context.json").exists())
        with self.assertRaises(FileExistsError):
            self.cli("init", *self.paths, "--package", "greeter", "--out", draft)
        with self.assertRaises(FileExistsError):
            self.cli("demo", "--out", self.dest)

    def test_examples_retain_synthetic_labels_even_outside_demo(self):
        copy = self.tmp / "copy.json"
        f.write(copy, self.doc)
        for i, command in enumerate([["demo"], ["check", copy, *self.paths]]):
            out = self.tmp / str(i)
            self.assertIn("READY_FOR_PLAN", self.cli(*command, "--out", out))
            for name in ("context", "decision"):
                path = out / (name + ".json")
                self.assertIs(spec.read(path)["synthetic"], True)
                self.assertEqual(path.stat().st_mode & 0o077, 0)

    def test_human_decisions_and_risk_issues_block(self):
        for key, wrong in [("compatibility", "breaking"), ("consumer_checks", {}),
                           ("open_questions", ["Which fallback?"]), ("reviewed_by", ""),
                           ("changed_case", True), ("preserved_case", 2), ("outcome", "TBD")]:
            with self.subTest(key=key):
                result = spec.review(self.doc | {key: wrong}, self.design, self.graph)
                self.assertEqual(result["decision"], "DISCUSS")
                self.assertIsNone(result["context"])

    def test_bad_design_cannot_be_accepted_by_refreshing_digest(self):
        for key, value in [("attempts", 0), ("issue", False), ("entrypoint", "other.module"),
                           ("owner", self.design["reviewer"]), ("unresolved", ["Storage?"]),
                           ("one_way_changes", ["migration"]), ("status", "proposed")]:
            d = self.design | {key: value}
            with self.subTest(key=key):
                r = spec.review(self.doc | {"design_sha256": f.digest(d)}, d, self.graph)
                self.assertEqual(r["decision"], "DISCUSS")
        self.design["cases"][2]["args"] = ["🌏" * 1600]
        self.doc["design_sha256"] = f.digest(self.design)
        self.assertIn("16 KiB", str(self.result()["questions"]))

    def test_unrelated_edit_preserves_plan_then_new_consumer_invalidates(self):
        self.row("navigation")["owner"] = "other-team"
        result = self.result()
        self.assertEqual(result["binding"], self.binding)
        self.assertNotEqual(result["catalog_sha256"], self.graph["catalog_sha256"])
        self.row("navigation")["depends_on"].append("greeter")
        r = self.result()
        self.assertNotEqual(r["binding"]["impact_sha256"], self.doc["impact_sha256"])
        self.assertIn("navigation", str(r["questions"]))
        self.assertIsNone(r["context"])

    def test_indirect_metadata_or_direct_edges_change_the_decision(self):
        self.row("storefront")["owner"] = "new-owner"
        self.assertIn("Affected packages", self.result()["questions"][0])
        self.row("storefront")["owner"] = "team-storefront"
        self.row("checkout-web")["depends_on"].remove("receipt-view")
        # Both direct consumers still exist at distance one, the web client at two.
        self.assertIn("Affected packages", self.result()["questions"][0])

    def test_cycle_or_unowned_direct_consumer_needs_a_person(self):
        self.row("welcome-api")["owner"] = "unassigned"
        self.row("text-utils")["depends_on"].append("greeter")
        q = str(self.result()["questions"])
        self.assertIn("cycle", q)
        self.assertIn("responsible for welcome-api", q)

    def test_guard_requires_matching_repository_base_package_and_both_inputs(self):
        for args, message in [
            ((None, spec.CATALOG, self.design, self.cfg, "a"*40), "both"),
            ((spec.SAMPLE, None, self.design, self.cfg, "a"*40), "both"),
            ((spec.SAMPLE, spec.CATALOG, self.design, self.cfg, "b"*40), "actual base"),
            ((spec.SAMPLE, spec.CATALOG, self.design, self.cfg | {"repo": "x/y"}, "a"*40), "covers")
        ]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                spec.guard(*args)
        foreign = self.cfg | {"editable": ["views/receipt/src/greeter.py"], "cwd": "views/receipt"}
        with self.assertRaisesRegex(ValueError, "outside"):
            spec.guard(spec.SAMPLE, spec.CATALOG, self.design, foreign, "a"*40)

    def test_bad_json_and_non_regular_file(self):
        p = self.tmp / "bad.json"
        for raw in ('{"k":false,"k":1}', '[]', '{"bad":NaN}', " " * 65537):
            p.write_text(raw)
            with self.assertRaises((ValueError, RuntimeError)):
                spec.read(p)
        link = self.tmp / "link"
        link.symlink_to(spec.SAMPLE)
        with self.assertRaises(ValueError):
            spec.read(link)

    def test_misidentified_behavior_stops_before_builder_call(self):
        with patch("tools.agent.score", return_value={0, 3}), patch("factory.build") as build:
            for i, (keep, change) in enumerate([(0, 3), (1, 2), (2, 3)]):
                b = self.binding | dict(preserved_case=keep, changed_case=change)
                with self.assertRaisesRegex(f.Stop, "Baseline contradicts"):
                    agent.experiment(self.cfg, self.snap, self.design, self.tmp / str(i), binding=b)
            build.assert_not_called()

    def test_plan_binding_recorded_draft_rechecks_and_no_notes_reach_models(self):
        argv = ["agent.py", "plan", str(spec.DESIGN), "--policy", "pilot.json",
                "--spec", str(spec.SAMPLE), "--catalog", str(spec.CATALOG)]
        answers = [{"files": [{"path": f.SAMPLE, "content": f.FIX}]},
                   {"pass": True, "reason": "contract"}, {"pass": True, "reason": "bounded"}]
        with patch("factory.snapshot", return_value=self.snap), patch("factory.policy", return_value=self.cfg), \
                patch("factory.model", side_effect=answers) as model, patch("factory.verify", return_value=[]), \
                patch("tools.agent.score", side_effect=[{0, 3}, set(range(4))]), redirect_stdout(StringIO()) as output:
            with patch.object(sys, "argv", argv):
                agent.main()
            plan_sha = output.getvalue().split()[-1]
            self.assertEqual(plan_sha, f.digest(dict(design=self.design, snapshot=self.snap, max_calls=5,
                                                     spec=self.binding)))
            argv[1] = "run"
            with patch.object(sys, "argv", argv + ["--approve", plan_sha, "--out", str(self.dest)]):
                agent.main()
            evidence = f.read(self.dest / "evidence.json")
            self.assertEqual(evidence["agent"]["spec"], self.binding)
            self.assertEqual(model.call_count, 3)
            for token in ("team-welcome", self.doc["problem"], self.doc["reviewed_by"], "receipt-view"):
                self.assertNotIn(token, str(model.call_args_list))
            draft = ["factory.py", "draft", str(self.dest), "--design", str(spec.DESIGN),
                     "--approve", f.digest(evidence)]
            changed = self.tmp / "new.json"
            f.write(changed, self.doc | {"problem": "New problem statement"})
            with patch("factory.publish", return_value="https://github.com/example/checkout/pull/8") as ship:
                with patch.object(sys, "argv", draft), self.assertRaisesRegex(ValueError, "both"):
                    f.main()
                with patch.object(sys, "argv", draft + ["--spec", str(changed), "--catalog", str(spec.CATALOG)]), \
                        self.assertRaisesRegex(f.Stop, "Spec"):
                    f.main()
                ship.assert_not_called()
                with patch.object(sys, "argv", draft + argv[-4:]):
                    f.main()
                ship.assert_called_once()

    def test_unbound_design_avoids_catalog_and_does_not_accept_late_binding(self):
        argv = ["agent.py", "plan", str(spec.DESIGN), "--policy", "pilot.json"]
        with patch("factory.snapshot", return_value=self.snap), patch.object(sys, "argv", argv), \
                patch("tools.catalog.load") as load, redirect_stdout(StringIO()) as output:
            agent.main()
            load.assert_not_called()
        self.assertEqual(output.getvalue().split()[-1],
                         f.digest(dict(design=self.design, snapshot=self.snap, max_calls=5)))
        self.dest.mkdir()
        f.write(self.dest / "evidence.json", {})
        with patch.object(sys, "argv", ["factory.py", "draft", str(self.dest), "--spec", str(spec.SAMPLE),
                                         "--approve", "x"]), patch("factory.publish") as publish:
            with self.assertRaisesRegex(f.Stop, "without a spec"):
                f.main()
            publish.assert_not_called()

    def test_design_examples_for_local_checks_are_executed_only_when_requested(self):
        root = self.tmp / "candidate"
        path = root / f.SAMPLE
        path.parent.mkdir(parents=True)
        path.write_text(f.FIX)
        argv = ["factory.py", "check", str(f.ROOT), str(root)]
        with patch("factory.verify", return_value=[]), patch("factory.model") as model, \
                patch("tools.agent.score", side_effect=[{0, 3}, set(range(4)), {0, 3}, {1, 2}]) as score, \
                redirect_stdout(StringIO()):
            with patch.object(sys, "argv", argv + ["--out", str(self.tmp / "plain")]):
                f.main()
                score.assert_not_called()
                self.assertNotIn("design", f.read(self.tmp / "plain/evidence.json"))
            argv += ["--design", str(spec.DESIGN)]
            with patch.object(sys, "argv", argv + ["--out", str(self.dest)]):
                f.main()
            d = f.read(self.dest / "evidence.json")["design"]
            self.assertEqual(d, dict(design_sha256=f.digest(self.design), baseline_passed=[0, 3],
                                     candidate_passed=[0, 1, 2, 3]))
            with patch.object(sys, "argv", argv + ["--out", str(self.tmp / "bad")]), \
                    self.assertRaisesRegex(f.Stop, "complete repair"):
                f.main()
            self.assertFalse((self.tmp / "bad").exists())
            model.assert_not_called()
