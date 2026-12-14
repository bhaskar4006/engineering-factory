"""Human behavior examples can guide work in other languages. They never enter the Python runner."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import agent
from tools import catalog
import factory as f
from tools import spec


class Handoff(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.graph = catalog.load(spec.CATALOG)
        self.design = spec.read(spec.HUMAN_DESIGN)
        self.answers = spec.read(spec.HUMAN_SAMPLE)
        self.cfg = f.policy(f.ROOT / "pilot.json")
        for fn in ("snapshot", "build", "model", "run_check", "publish", "api"):
            avoid = patch.object(f, fn, side_effect=AssertionError("Unexpected factory action"))
            avoid.start()
            self.addCleanup(avoid.stop)

    def check(self, **fields):
        behavior = self.design | fields
        answers = self.answers | {"design_sha256": f.digest(behavior)}
        return spec.review(answers, behavior, self.graph)

    def test_examples_go_typescript_http_and_python_labels_are_always_inert(self):
        for label in ("GET /welcome", "welcome.New", "sdk/src/welcome.ts#format", "src.greeter.greet",
                      "UI · Visitor opens the welcome page"):
            with self.subTest(entrypoint=label):
                result = self.check(entrypoint=label)
                self.assertEqual("READY_FOR_HANDOFF", result["decision"])
                self.assertEqual("human", result["kind"])
                context = result["context"]
                self.assertEqual("human", context["kind"])
                self.assertEqual(label, context["design"]["entrypoint"])
                self.assertEqual(self.design["cases"][0], context["design"]["preserved"])
                self.assertEqual(self.design["cases"][1], context["design"]["changed"])
                self.assertEqual("checkout-web", context["consumers"][0]["id"])
                self.assertNotIn("builder", context["role_map"])
                for label in ("API maintainer", "Independent client reviewer", "operator notes",
                              '"language": "xx"', '"issue"', '"attempts"'):
                    self.assertNotIn(label, json.dumps(context))

    def test_human_status_compatibility_and_ownership(self):
        repeated = [self.design["cases"][0]] * 2
        for changes in [dict(cases=repeated), dict(size="large"), dict(status="draft"),
                        dict(owner="INDEPENDENT   CLIENT REVIEWER"), dict(one_way_changes=["migration"]),
                        dict(unresolved=["caller impact"]), dict(entrypoint="unresolved\nquestion")]:
            with self.subTest(changes=changes):
                result = self.check(**changes)
                self.assertEqual("DISCUSS", result["decision"])
                self.assertIsNone(result["context"])
        for changes in [dict(consumer_checks={}), dict(compatibility="breaking"),
                        dict(preserved_case=1), dict(open_questions=["Which client?"])]:
            result = spec.review(self.answers | changes, self.design, self.graph)
            self.assertEqual("DISCUSS", result["decision"])
            self.assertIsNone(result["context"])

    def test_a_changed_caller_or_design_invalidates_the_handoff(self):
        updated = self.design | {"choice": "Change the client translation table."}
        result = spec.review(self.answers, updated, self.graph)
        self.assertIn("Design changed", result["questions"][0])
        raw = deepcopy({k: self.graph[k] for k in ("schema", *catalog.LIMITS)})
        client = next(row for row in raw["packages"] if row["id"] == "navigation")
        client["depends_on"].append("welcome-api")
        result = spec.review(self.answers, self.design, catalog.validate(raw))
        self.assertIsNone(result["context"])
        self.assertIn("navigation", " ".join(result["questions"]))

    def test_unknown_mixed_or_executable_fields_are_refused(self):
        for fields in (dict(kind="guessed"), dict(kind=None), dict(issue=1), dict(attempts=1), dict(status="approved"),
                       dict(shell="n/a")):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.check(**fields)
        for doc in (self.answers | {"kind": "unknown"}, spec.read(spec.SAMPLE)):
            with self.assertRaises(ValueError):
                spec.review(doc, self.design, self.graph)
        with self.assertRaises(ValueError):
            spec.review(self.answers, spec.read(spec.DESIGN), self.graph)

    def test_cli_files_are_synthetic_minimal_and_new(self):
        flags = ["--design", str(spec.HUMAN_DESIGN), "--catalog", str(spec.CATALOG)]
        template = self.root / "draft.json"
        output = self.root / "ready"
        with redirect_stdout(StringIO()) as messages:
            self.assertEqual(0, spec.main(["init", *flags, "--package", "welcome-api", "--out", str(template)]))
            self.assertEqual("human", spec.read(template)["kind"])
            self.assertEqual(0, spec.main(["grill", str(template), *flags]))
            self.assertEqual(1, spec.main(["check", str(template), *flags, "--out", str(self.root / "notready")]))
            self.assertFalse((self.root / "notready/context.json").exists())
            self.assertEqual(0, spec.main(["check", str(spec.HUMAN_SAMPLE), *flags, "--out", str(output)]))
        for token in ("READY_FOR_HANDOFF", "DISCUSS", spec.QUESTIONS["problem"]):
            self.assertIn(token, messages.getvalue())
        for filename in ("context.json", "decision.json"):
            data = spec.read(output / filename)
            self.assertIs(data["synthetic"], True)
            self.assertEqual("human", data["kind"])
            self.assertEqual(0, (output / filename).stat().st_mode & 0o077)

    def test_writer_cannot_start_from_either_human_document(self):
        d = self.design | {"entrypoint": "src.greeter.greet"}
        for work in (lambda: agent.probe(d), lambda: agent.score(self.cfg, {}, d),
                     lambda: agent.experiment(self.cfg, {}, d, self.root / "run")):
            with self.assertRaises(f.Stop):
                work()
        self.assertFalse((self.root / "run").exists())
        binding = self.check()["binding"]
        with self.assertRaises(f.Stop):
            agent.experiment(self.cfg, {}, spec.read(spec.DESIGN), self.root / "run", binding=binding)
        for spec_path, design_path in ((spec.HUMAN_SAMPLE, spec.DESIGN), (spec.SAMPLE, spec.HUMAN_DESIGN),
                                       (spec.HUMAN_SAMPLE, spec.HUMAN_DESIGN)):
            with self.assertRaisesRegex(ValueError, "handoff"):
                spec.guard(spec_path, spec.CATALOG, spec.read(design_path), self.cfg, "a"*40)
            for command in ("plan", "run"):
                argv = ["agent.py", command, str(design_path), "--policy", "pilot.json",
                        "--spec", str(spec_path), "--catalog", str(spec.CATALOG)]
                if command == "run":
                    argv += ["--approve", "a"*64, "--out", str(self.root / "run")]
                with patch.object(sys, "argv", argv), self.assertRaises((f.Stop, ValueError)):
                    agent.main()
        self.assertFalse((self.root / "run").exists())

    def test_check_and_draft_reject_even_a_python_looking_label(self):
        path = self.root / "example.json"
        d = self.design | {"entrypoint": "src.greeter.greet"}
        f.write(path, d)
        argv = ["factory.py", "check", str(f.ROOT), str(f.ROOT), "--design", str(path),
                "--out", str(self.root / "result")]
        with patch.object(sys, "argv", argv), self.assertRaises(f.Stop):
            f.main()
        self.assertFalse((self.root / "result").exists())
        argv = ["factory.py", "draft", str(self.root), "--design", str(path), "--approve", "a"*64]
        f.write(self.root / "design.json", d)
        for evidence in ({}, {"agent": {"design_sha256": f.digest(d)}}):
            (self.root / "evidence.json").write_text(json.dumps(evidence))
            with patch.object(sys, "argv", argv), self.assertRaises(f.Stop):
                f.main()
