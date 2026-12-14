import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import agent
import factory as f
from tools import release


class ImplementationLoop(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.out = self.tmp / "run"
        self.cfg = f.policy(f.ROOT / "pilot.json")
        self.design = agent.design(agent.DEMO, self.cfg)
        self.files = {n: (f.ROOT / n).read_text() for n in self.cfg["files"]}
        self.snap = dict(base="example", number=1, body=f.EXAMPLE, files=self.files)

    def test_decision_gates(self):
        for key, val in (("issue", False), ("one_way_changes", ["changing schema"]), ("status", "pending"),
                         ("size", "subsystem"), ("attempts", 0), ("attempts", 4), ("attempts", True),
                         ("reviewer", "TBD"), ("staging", "Pending."), ("rollback", "todo"), ("owner", "unknown"),
                         ("owner", self.design["reviewer"]), ("entrypoint", "src.other.greet"),
                         ("unresolved", ["Who handles blank strings?"]), ("staging", " ")):
            p = self.tmp / (key + str(val).replace("/", "-")[:10])
            p.write_text(json.dumps(self.design | {key: val}))
            with self.subTest(key=key), self.assertRaises(f.Stop):
                agent.design(p, self.cfg)

    def test_duplicate_input(self):
        item = self.design["cases"][0]
        p = self.tmp / "design.json"
        f.write(p, self.design | {"cases": [item, item]})
        with self.assertRaisesRegex(f.Stop, "distinct"):
            agent.design(p, self.cfg)

    def test_keep_discard_restore(self):
        with patch.object(f, "model") as calls:
            result = agent.experiment(self.cfg, self.snap, self.design, self.out, demo=True, host=True)
            calls.assert_not_called()
        log = [json.loads(x) for x in (self.out / "trials.jsonl").read_text().splitlines()]
        self.assertEqual([x["verdict"] for x in log], ["baseline", "keep", "discard", "keep"])
        self.assertEqual(log[2]["lost"], [3])
        self.assertEqual(result["changes"], {f.SAMPLE: f.FIX})
        self.assertEqual(result["agent"]["model_calls"], 0)

    def test_live_limited_with_fresh_review(self):
        answers = [{"files": [{"path": f.SAMPLE, "content": f.FIX}]},
                   {"pass": True, "reason":"meets examples"}, {"pass": True, "reason":"reversible"}]
        with patch("factory.model", side_effect=answers) as model, patch("factory.verify", return_value=[]), \
                patch("tools.agent.score", side_effect=[{0,3},set(range(4))]):
            result = agent.experiment(self.cfg, self.snap, self.design, self.out)
            self.assertEqual(result["agent"]["model_calls"], 3)
            self.assertEqual(model.call_count, 3)
            self.assertNotIn(self.cfg["probe"], str(model.call_args_list))

    def test_no_hidden_retry(self):
        with patch("factory.build", return_value={f.SAMPLE:f.FIX}) as build, \
                patch("tools.agent.score", side_effect=[{0},set(range(4))]), \
                patch("factory.verify", side_effect=f.Stop("hidden failure")):
            with self.assertRaisesRegex(f.Stop, "hidden failure"):
                agent.experiment(self.cfg, self.snap, self.design, self.out)
            build.assert_called_once()
            self.assertFalse((self.out / "evidence.json").exists())

    def test_no_unsafe_host_execution(self):
        with self.assertRaisesRegex(f.Stop, "isolation"):
            agent.experiment(self.cfg, self.snap, self.design, self.out, host=True)

    def test_repeat_proposal(self):
        with patch("factory.build", return_value={f.SAMPLE: f.FIX}), patch("tools.agent.score", return_value={0}):
            with self.assertRaisesRegex(f.Stop, "Repeated proposal"):
                agent.experiment(self.cfg, self.snap, self.design, self.out)

    def test_crash_exhaustion(self):
        with patch("tools.agent.score", side_effect=[{0}, None, None, None]):
            with self.assertRaisesRegex(f.Stop, "exhausted"):
                agent.experiment(self.cfg, self.snap, self.design, self.out, demo=True)
            self.assertFalse((self.out / "evidence.json").exists())

    def test_malformed_policy(self):
        raw = f.read(f.ROOT / "pilot.json")
        bogus = [("files", "src/path"), ("files", raw["files"] * 2), ("builder", " "),
                 ("reviewer", None), ("holdout", raw["files"][0]), ("regression_pattern", ".+"),
                 ("regression_pattern", "["), ("regression_pattern", "")]
        for k, v in bogus:
            path = self.tmp / "policy"
            path.write_text(json.dumps(raw | {k:v}))
            with self.subTest(k=k), self.assertRaises(f.Stop):
                f.policy(path)

    def test_template_is_not_a_specification(self):
        with self.assertRaises(f.Stop):
            f.dependencies((f.ROOT / ".github/ISSUE_TEMPLATE/factory.md").read_text())

    def test_no_reuse_of_cancelled_issue(self):
        with self.assertRaisesRegex(release.PlanError, "without completion"):
            release.verify({"number":7, "state":"closed","state_reason":"not_planned"}, {})

    def test_cost_preflight(self):
        argv = ["factory.py", "build", "1", "--approve", f.digest(self.snap), "--out", str(self.out)]
        with patch.object(sys, "argv", argv), patch("factory.snapshot", return_value=self.snap), \
                patch("factory.verify", side_effect=f.Stop("unavailable")), patch("factory.model") as model:
            with self.assertRaisesRegex(f.Stop, "unavailable"):
                f.main()
            model.assert_not_called()

    def test_design_change_invalidates_draft(self):
        self.out.mkdir()
        f.write(self.out/"evidence.json", {"agent": {"design_sha256":"old"}})
        argv = ["factory.py","draft",str(self.out),"--approve","a","--design",str(agent.DEMO)]
        with patch.object(sys, "argv", argv), patch("factory.publish") as publish:
            with self.assertRaisesRegex(f.Stop, "changed agent design"):
                f.main()
            publish.assert_not_called()
