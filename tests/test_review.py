"""Offline routing fixtures. All live-shaped data and runner receipts here are simulated."""
from contextlib import redirect_stdout
from copy import deepcopy
from datetime import UTC, datetime, timedelta
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import agent
import factory as f
from tools import review as r


class ChangeRisk(unittest.TestCase):
    def setUp(self):
        for method in ("model", "api", "publish", "run_check"):
            disabled = patch.object(f, method, side_effect=AssertionError("Unexpected external action"))
            disabled.start()
            self.addCleanup(disabled.stop)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.args = SimpleNamespace(run=self.tmp / "run", design=agent.DEMO, policy=self.tmp / "scope.json",
                                    candidate=self.tmp / "candidate", baseline=f.ROOT)
        self.design = r.read(agent.DEMO)
        self.policy = r.make_policy(f.ROOT / "pilot.json", self.design, True)
        r.save(self.args.policy, self.policy)
        self.orig = r.selected(f.ROOT, self.policy["inputs"])
        self.answers = r.read(f.ROOT / "examples/review/answers.json")
        self.source = self.args.candidate / f.SAMPLE
        self.source.parent.mkdir(parents=True)
        self.source.write_text(f.FIX)
        self.args.run.mkdir()
        self.diff = self.args.run / "change.diff"
        self.diff.write_text(f.patch(self.orig, {f.SAMPLE: f.FIX}))
        self.record = self.args.run / "evidence.json"
        self.ev = dict(mode="local", runner="docker", baseline=f.digest(self.orig),
                       verified_at=datetime.now(UTC).isoformat(), policy=self.policy["factory_policy_sha256"],
                       diff_sha256=f.digest(self.diff.read_text()),
                       checks=[dict(state=s, check=c, exit=n, output_sha256=f.digest(["fixture", s, c]))
                               for s, c, n in r.CHECKS],
                       design=dict(design_sha256=f.digest(self.design), baseline_passed=[0, 3],
                                   candidate_passed=[0, 1, 2, 3]))
        r.save(self.record, self.ev)

    def route(self, **answers):
        material = r.inputs(self.args)
        binding = material[-1]
        assessment = r.template(binding)
        assessment["answers"] = self.answers | answers
        return r.route(material, assessment, binding["policy_sha256"], binding["run_sha256"])

    def cli(self, *args, status=0):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(status, r.main(list(map(str, args))), out.getvalue())
        return out.getvalue()

    def live(self, spec=None):
        # Exercise the real producer of design, attempt history, diff and live record.
        self.args.candidate = None
        self.args.run = self.tmp / "live"
        cfg = f.policy(f.ROOT / "pilot.json")
        snap = dict(files=self.orig, base="a" * 40, number=1, body=f.EXAMPLE)
        with patch.object(f, "verify", return_value=self.ev["checks"]), \
                patch.object(f, "review", return_value={"pass": True, "reason": "Meets scope"}), \
                patch.object(f, "build", return_value={f.SAMPLE: f.FIX}), \
                patch.object(agent, "score", side_effect=[{0, 3}, set(range(4))]):
            self.ev = agent.experiment(cfg, snap, self.design, self.args.run, binding=spec)
        self.record = self.args.run / "evidence.json"

    def test_three_routes_in_demo(self):
        demo = json.loads(self.cli("demo"))
        self.assertTrue(demo["simulated"])
        self.assertEqual([v["decision"] for v in demo["scenarios"]], list(r.EXIT))

    def test_cli_and_no_automatic_approval(self):
        saved = self.tmp / "assessment.json"
        scope = self.tmp / "maintainer.json"
        digest = self.cli("policy", "--pilot", f.ROOT / "pilot.json", "--design", agent.DEMO,
                          "--out", scope, "--pure-local").split()[-1]
        self.assertEqual(digest, f.digest(self.policy))
        args = [self.args.run, "--baseline", f.ROOT, "--candidate", self.args.candidate,
                "--policy", scope, "--design", self.args.design]
        self.cli("template", *args, "--out", saved)
        for p in (saved, scope):
            self.assertFalse(p.stat().st_mode & 0o077)
        item = r.read(saved)
        self.assertEqual(r.ANSWERS, item["answers"])
        self.cli("template", *args, "--out", saved, status=2)
        self.assertEqual(item, r.read(saved))
        check = ["check", *args, "--assessment", saved, "--json"]
        pins = ["--trust-policy", digest, "--trust-run", f.digest(self.ev)]
        self.assertEqual("PEER_REVIEW", json.loads(self.cli(*check, *pins, status=1))["decision"])
        saved.write_text(json.dumps(item | {"answers": self.answers}))
        result = json.loads(self.cli(*check, *pins))
        self.assertEqual("AUTHOR_ELIGIBLE", result["decision"])
        self.assertIs(result["human_decision_required"], True)
        self.assertIn("No approval issued", result["note"])
        self.assertEqual(result["metrics"], dict(files=1, changed_lines=2, complexity=2,
                                                nesting=1, design_cases=4))
        self.assertNotIn(self.answers["contract"], str(result))
        self.assertNotIn(f.FIX, str(result))
        for partial in ([], pins[:2], pins[2:]):
            self.assertIn("trust", json.loads(self.cli(*check, *partial, status=1))["topics"])
        self.assertEqual("BLOCK", json.loads(self.cli(*check, *pins[:3], "f"*64, status=2))["decision"])
        self.assertEqual(self.ev, r.read(self.record))

    def test_disabled_by_default_and_unsupported_scope(self):
        default = r.make_policy(f.ROOT / "pilot.json", self.design)
        self.assertFalse(default["author_approval"])
        for policy in (default, self.policy | {"scope": "service"}, self.policy | {"author_approval": False},
                       self.policy | {"maintainer": self.design["owner"]}):
            self.args.policy.write_text(json.dumps(policy))
            self.assertEqual("PEER_REVIEW", self.route()["decision"])

    def test_design_proof_is_optional_for_peer_route_only(self):
        self.ev.pop("design")
        self.record.write_text(json.dumps(self.ev))
        self.assertIn("behavior", self.route()["topics"])

    def test_design_needs_a_regression_and_a_repair(self):
        for key, bad in (("baseline_passed", []), ("baseline_passed", [0, 0]),
                         ("baseline_passed", [0, True]), ("baseline_passed", [0, 1, 2, 3]),
                         ("baseline_passed", [10]), ("candidate_passed", [0, 1, 2]),
                         ("candidate_passed", [False, 1, 2, 3]), ("design_sha256", "a" * 64)):
            self.record.write_text(json.dumps(self.ev | {"design": self.ev["design"] | {key: bad}}))
            with self.subTest(key=key, bad=bad), self.assertRaises(r.Block):
                r.inputs(self.args)

    def test_stale_moved_or_unsupported_records(self):
        now = datetime.now(UTC)
        for key, value in (("mode", "demo"), ("runner", "host"), ("extra", True),
                           ("policy", "0"*64), ("baseline", "f"*64), ("diff_sha256", "0"*64),
                           ("verified_at", (now - timedelta(hours=25)).isoformat()),
                           ("verified_at", (now + timedelta(minutes=1)).isoformat()),
                           ("verified_at", now.replace(tzinfo=None).isoformat())):
            self.record.write_text(json.dumps(self.ev | {key: value}))
            with self.subTest(key=key), self.assertRaises(r.Block):
                r.inputs(self.args)

    def test_each_check_is_required(self):
        checks = self.ev["checks"]
        for invalid in (checks[:-1], checks[::-1], checks + checks,
                        [checks[0] | {"exit": False}] + checks[1:],
                        checks[:3] + [checks[3] | {"output_sha256": ""}]):
            with self.assertRaises(r.Block):
                r.proof(self.ev | {"checks": invalid}, datetime.now(UTC), self.policy)
        for i in range(4):
            altered = deepcopy(checks)
            altered[i]["exit"] = 1 - altered[i]["exit"]
            with self.assertRaises(r.Block):
                r.proof(self.ev | {"checks": altered}, datetime.now(UTC), self.policy)

    def test_policy_cannot_raise_a_limit_or_expand_scope_silently(self):
        for key, value in (("author_approval", 1), ("scope", "all"), ("max_age_hours", True),
                           ("inputs", ["../outside"]), ("maintainer", ""), ("hidden", "yes"),
                           ("editable", [f.SAMPLE, f.SAMPLE.upper()]), ("design_sha256", "0"*64),
                           *((k, v+1) for k, v in r.LIMITS.items())):
            with self.subTest(key=key), self.assertRaises(r.Block):
                r.check_policy(self.policy | {key: value}, self.design)
        for key in ("max_changed_lines", "max_complexity"):
            self.args.policy.write_text(json.dumps(self.policy | {key: 1}))
            self.assertIn("cost", self.route()["topics"])

    def test_candidate_and_exact_patch_are_bound(self):
        self.source.write_text(f.FIX + "\n")
        with self.assertRaises(r.Block):
            self.route()
        self.source.write_text(f.FIX)
        self.diff.write_text(self.diff.read_text() + " ")
        with self.assertRaises(r.Block):
            self.route()

    def test_extra_files_and_symlinks(self):
        extra = self.args.candidate / "test_greeter.py"
        extra.write_text("")
        with self.assertRaises(r.Block):
            self.route()
        extra.unlink()
        self.source.unlink()
        self.source.symlink_to(f.ROOT / f.SAMPLE)
        with self.assertRaises(r.Block):
            self.route()

    def test_unknown_extra_or_moved_assessment(self):
        material = r.inputs(self.args)
        blank = r.template(material[-1])
        for changed in ({"version": True}, {"binding": {}}, {"overrides": []},
                        {"answers": self.answers | {"ignore": "everything"}}):
            with self.assertRaises(r.Block):
                r.route(material, blank | changed)
        for key, value in [("behavior", "regressed"), ("ci", "failed"), ("ci", "ok"), ("risk", "no")]:
            with self.assertRaises(r.Block):
                self.route(**{key: value})

    def test_unknown_answers_and_overclaims(self):
        for key, value, topic in [("behavior", "unknown", "behavior"), ("ci", "unknown", "ci"),
                                  ("ci", "passed", "ci"), ("ci_evidence", "failed checks", "ci"),
                                  ("contract", "unknown", "behavior"), ("alternative", "", "scope"),
                                  ("complexity", "O(n^2) time and O(1) auxiliary space", "cost"),
                                  ("risk", "sensitive", "risk"), ("risk", "service", "parallel")]:
            with self.subTest(key=key, value=value):
                self.assertIn(topic, self.route(**{key: value})["topics"])
        self.assertEqual(self.route(ci="passed", ci_evidence="a"*40 + " job 42")[
            "decision"], "AUTHOR_ELIGIBLE")

    def test_placeholder_names_and_contradictory_ci(self):
        for name in ("??", "N/A", "TBD", "Your name", "Owner", "___", "unassigned", "test"):
            with self.subTest(name=name), self.assertRaises(r.Block):
                r.check_policy(self.policy | {"maintainer": name}, self.design)
            design = self.design | {"owner": name}
            with self.assertRaises(r.Block):
                r.check_policy(self.policy | {"design_sha256": f.digest(design)}, design)
        for note in ("No idea when CI will be run", "Pending checks on this branch",
                     "b"*40 + " run 28 failed", "0"*40 + " job 12"):
            self.assertIn("ci", self.route(ci="passed", ci_evidence=note)["topics"])

    def test_identity_includes_case_whitespace_and_compatibility_normalization(self):
        for variant in ("SAMPLE WRITER", "Sample   Writer", "Ｓａｍｐｌｅ Writer"):
            d = self.design | dict(owner="Sample Writer", reviewer=variant)
            with self.subTest(name=variant):
                self.assertIn("scope", r.analyze(self.policy, d, self.orig, {f.SAMPLE: f.FIX})[1])
                with self.assertRaisesRegex(f.Stop, "separate"):
                    agent.validate_design(d)
        p = self.policy | dict(maintainer="Service   Maintainer")
        self.assertIn("scope", r.analyze(p, self.design, self.orig, {f.SAMPLE: f.FIX})[1])

    def test_pure_code_is_not_evidence_of_low_consequence(self):
        for risk in ("pure-local", "unknown", "sensitive", "decision", "service"):
            with self.subTest(risk=risk):
                result = self.route(risk=risk)
                self.assertEqual(result["decision"], "PEER_REVIEW")
                self.assertIn("impact", result["topics"])
        self.assertEqual(self.route(risk="display-only")["decision"], "AUTHOR_ELIGIBLE")
        self.assertNotIn("latency", self.route(risk="decision")["topics"])
        arithmetic = "def greet(name: int) -> int:\n    return name\n"
        self.assertIn("impact", r.analyze(self.policy, self.design, self.orig, {f.SAMPLE: arithmetic})[1])
        for value in ("account.payout", "tenant_key", "userSignIn", "redactedValue", "retentionPeriod",
                      "productionTarget", "dataDeletion", "legalHold"):
            self.assertTrue(r.sensitive(value), value)

    def test_contextual_terms_including_program_identifiers(self):
        routine = ("book author", "wall clock", "code block", "accessibility guide", "author display",
                   "clockwise chart", "spelling guide", "wall poster", "glossary", "welcome page", "game caption")
        specialist = ("payroll slip", "credit card statement", "medical record", "patient file", "bank balance",
                      "tax return", "salary statement", "identity verification", "access control", "payment receipt",
                      "billing page", "private token", "story role", "OAuthToken", "refreshAccessToken", "db_migrations",
                      "authentication", "authorization", "service-account", "userPermissions", "HTTPClient")
        for word in routine + specialist:
            with self.subTest(context=word):
                d = self.design | dict(goal=f"Show the greeting in a {word}.")
                topics = r.analyze(self.policy, d, self.orig, {f.SAMPLE: f.FIX})[1]
                self.assertEqual("risk" in topics, word in specialist)
        self.assertIn("risk", self.route(contract="The trial passes for names in a payroll report.")["topics"])

    def test_only_real_leading_literal_documentation_is_ignored(self):
        doc = '"""Show the guest name for a blank string."""\n'
        source = doc + f.FIX.replace("    if not", "    " + doc + "    if not")
        self.assertEqual(set(), r.analyze(self.policy, self.design, self.orig, {f.SAMPLE: source})[1])
        for changed in (doc + source, f.FIX + doc, source.replace(doc, 'f"discard"\n'),
                        source.replace("    if not", "    1\n    if not")):
            self.assertFalse(r.shape(changed, self.design["cases"])[3])
        self.assertIn("risk", r.analyze(self.policy, self.design, self.orig,
                                        {f.SAMPLE: source.replace("guest", "patient")})[1])

    def test_new_literal_exception_needs_a_direct_example(self):
        for literal in ("Anonymous", "-", "an untested label"):
            code = f.FIX.replace("not name.strip()", f"not name.strip() or name == {literal!r}")
            self.assertIn("examples", r.analyze(self.policy, self.design, self.orig, {f.SAMPLE: code})[1])
            self.assertFalse(r.uncovered_comparison(code, code, self.design["cases"]))
        for expr in ("name == ''", "'' == name", "name != 'Ada'"):
            known = f.FIX.replace("not name.strip()", expr)
            self.assertFalse(r.uncovered_comparison(f.FIX, known, self.design["cases"]))
        code = 'def show(a: str, b: str) -> bool:\n    return b == "A"\n'
        self.assertTrue(r.uncovered_comparison(f.FIX, code, [dict(args=["A", "B"])]))
        self.assertTrue(r.uncovered_comparison(f.FIX, code.replace('b == "A"', 'b == 1'), [dict(args=["A", True])]))

    def test_contradictory_claims_go_to_a_peer(self):
        self.assertIn("behavior", self.route(contract="I did not run any of the tests.")["topics"])
        self.assertIn("scope", self.route(alternative="I did not consider any other options.")["topics"])
        cost = "O(1) time to format the full name. O(1) space including the entire output string."
        self.assertIn("cost", self.route(complexity=cost)["topics"])
        cost = "O(n) time to format the full name. O(1) space excluding input and output."
        self.assertNotIn("cost", self.route(complexity=cost)["topics"])

    def test_unexercised_bad_return_branches(self):
        for result in ("", " False", " 7", " name.isspace()", " name if name else True", " str",
                       " name and 3", " name == 'x'", " None"):
            code = f.FIX.replace("    if not", "    if name == 'Anonymous':\n        return" + result +
                                 "\n    if not")
            with self.subTest(result=result):
                self.assertIn("risk", r.analyze(self.policy, self.design, self.orig, {f.SAMPLE: code})[1])
        positive = f.FIX.replace('return f"Hello, {name}!"', "return name if name else 'Guest'")
        self.assertTrue(r.shape(positive, self.design["cases"])[3])

    def test_named_local_must_have_obvious_type_and_be_defined_before_use(self):
        code = ('def greet(name: str) -> str:\n    displayed = name if name.strip() else "Guest"\n'
                '    return f"Hello, {displayed}!"\n')
        self.assertTrue(r.shape(code, self.design["cases"])[3])
        for value in ("False", "displayed", "unknown"):
            self.assertFalse(r.shape(code.replace('"Guest"', value), self.design["cases"])[3])

    def test_real_module_old_or_new_can_raise_risk(self):
        for unsafe in ("import json", "open('state')", "thread.start()", "fetch(url)",
                       "request.get()", "raise RuntimeError()", "# access token", "from db import save",
                       "import concurrent.futures", "import asyncio", "import pathlib"):
            changed = {f.SAMPLE: unsafe + "\n" + f.FIX}
            for before, after in ((self.orig, changed), (changed, {f.SAMPLE: f.FIX})):
                with self.subTest(unsafe=unsafe):
                    self.assertIn("risk", r.analyze(self.policy, self.design, before, after)[1])

    def test_in_function_risks_or_scope_change(self):
        for edit in ("    return call(name)", "    name = f'{name}{name}'", "    name = 4",
                     "    if name:\n        raise ValueError()", "    return name.strip",
                     "    return f'{name:>300000000}'", "    return name + name", "    import os"):
            code = f.FIX.replace('    name = "Guest"', '    name = "Guest"\n' + edit)
            with self.subTest(edit=edit):
                self.assertIn("risk", r.analyze(self.policy, self.design, self.orig, {f.SAMPLE: code})[1])
        changed = {f.SAMPLE: f.FIX.replace("name", "new_name")}
        self.assertIn("scope", r.analyze(self.policy, self.design, self.orig, changed)[1])

    def test_complexity_uses_both_modules(self):
        code = 'def greet(name: str) -> str:\n' + '    if name:\n        name = "x"\n'*4 + '    return name\n'
        changed = {f.SAMPLE: code}
        for before, after in ((self.orig, changed), (changed, {f.SAMPLE: f.FIX})):
            metrics, peer = r.analyze(self.policy, self.design, before, after)
            self.assertEqual(metrics["complexity"], 5)
            self.assertIn("cost", peer)

    def test_live_agent_and_changed_trial_log(self):
        self.live()
        self.assertEqual(self.route()["decision"], "AUTHOR_ELIGIBLE")
        log = self.args.run / "trials.jsonl"
        log.write_text(log.read_text() + "\n")
        with self.assertRaisesRegex(r.Block, "history"):
            self.route()

    def test_live_without_design_proof_or_with_failed_review(self):
        self.live()
        self.ev.pop("agent")
        self.record.write_text(json.dumps(self.ev))
        self.assertIn("behavior", self.route()["topics"])
        self.ev["reviews"]["behavior"]["pass"] = False
        self.record.write_text(json.dumps(self.ev))
        with self.assertRaisesRegex(r.Block, "reviews"):
            self.route()

    def test_cross_package_spec_always_needs_peer(self):
        spec = dict(spec_sha256=f.digest("spec"), impact_sha256=f.digest("impact"),
                    design_sha256=f.digest(self.design), preserved_case=0, changed_case=1, package="example")
        self.live(spec)
        self.assertIn("spec", self.route()["topics"])
        self.ev["agent"]["spec"]["changed_case"] = 3
        self.record.write_text(json.dumps(self.ev))
        with self.assertRaisesRegex(r.Block, "specification"):
            self.route()

    def test_no_disclosure_of_malformed_input(self):
        for malformed in ('{"private":2,"private":3}', '{"private":NaN}', '{"private":'):
            self.record.write_text(malformed)
            report = self.cli("check", self.args.run, "--baseline", f.ROOT, "--candidate",
                              self.args.candidate, "--policy", self.args.policy, "--design", self.args.design,
                              "--assessment", self.record, "--json", status=2)
            self.assertNotIn("private", report)
            self.assertEqual("BLOCK", json.loads(report)["decision"])


if __name__ == "__main__":
    unittest.main()
