"""Offline parallel-worker tests. All live transports are replaced with local fakes."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import factory
from tools import parallel


class BatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "attempt"
        self.path = self.root / "batch.local.json"
        self.cfg = factory.read(parallel.ROOT / "pilot.json")
        self.cfg["holdout"] = "probe.py"
        (self.root / "probe.py").write_text("print('ok')\n")
        self.batch = {"workers": 2, "request_limit": 6, "tasks": []}
        self.add_job("aa", 1, "org/first")
        self.add_job("bb", 2, "org/second")

    def add_job(self, key, issue, repo, **changes):
        name = f"{key}.local.json"
        factory.write(self.root / name, self.cfg | dict(repo=repo) | changes)
        self.batch["tasks"].append(dict(id=key, policy=name, issue=issue, approval="c" * 64))

    def save(self):
        self.path.write_text(json.dumps(self.batch), encoding="utf8")

    def load(self, live=True):
        self.save()
        return parallel.load_manifest(self.path, live)

    def test_preview_has_no_side_effects(self):
        self.batch["tasks"][0]["approval"] = None
        self.save()
        output = StringIO()
        with patch("tools.parallel.subprocess.run") as execute, redirect_stdout(output):
            self.assertEqual(parallel.main([str(self.path)]), 0)
            execute.assert_not_called()
        summary = json.loads(output.getvalue())
        self.assertEqual(summary["mode"], "preview")
        self.assertEqual(summary["request_ceiling"], 6)
        self.assertFalse(summary["tasks"][0]["has_approval"])
        self.assertFalse(self.out.exists())

    def test_bad_inputs_block_before_dispatch(self):
        for name, value in [("approval", None), ("approval", "no"), ("issue", True), ("issue", -4),
                            ("policy", "../escape.json"), ("policy", ".env"), ("id", "bb"), ("id", "x/y")]:
            with self.subTest(name=name, value=value), patch.dict(self.batch["tasks"][0], {name: value}):
                with self.assertRaises(ValueError):
                    self.load()
        for name, value in [("workers", False), ("workers", 0), ("workers", 5),
                            ("request_limit", 5), ("request_limit", 10.5), ("tasks", [])]:
            with self.subTest(name=name, value=value), patch.dict(self.batch, {name: value}):
                with self.assertRaises(ValueError):
                    self.load()
        self.path.write_text('{"tasks": [], "tasks": {}}')
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            parallel.load_manifest(self.path, False)

    def test_both_explicit_flags_required(self):
        self.save()
        with patch("tools.parallel.execute") as launch, redirect_stderr(StringIO()):
            for argv in [[str(self.path), "--out", str(self.out)], [str(self.path), "--run"],
                         ["demo", "--run"]]:
                self.assertEqual(parallel.main(argv), 2)
            launch.assert_not_called()
            self.assertFalse(self.out.exists())

    def test_batch_conflicts_include_file_and_directory_replacements(self):
        jobs, _, _ = self.load()
        first, second = jobs
        first.config.update(files=["src/notify"], editable=["src/notify"])
        second.config.update(repo=first.config["repo"], base="rewrite",
                             files=["src/other.py", "src/Notify/templates.py"], editable=["src/other.py"])
        for pair in ((first, second), (second, first)):
            with self.assertRaisesRegex(ValueError, "input"):
                parallel.check_pair(*pair)
        second.config.update(files=["src/notify_helpers.py"], editable=["src/notify_helpers.py"])
        parallel.check_pair(*jobs)

    def test_read_and_write_conflicts(self):
        jobs, _, _ = self.load()
        different_repo = jobs[1]
        cfg = different_repo.config
        cfg["repo"] = "Org/FIRST"
        with self.assertRaisesRegex(ValueError, "input"):
            parallel.check_pair(*jobs)
        cfg["files"] = ["src/other.py", factory.SAMPLE.upper()]
        cfg["editable"] = ["src/other.py"]
        with self.assertRaisesRegex(ValueError, "input"):
            parallel.check_pair(different_repo, jobs[0])
        cfg["files"] = ["src/other.py", jobs[0].config["files"][1]]
        parallel.check_pair(*jobs)  # Shared read-only test context is fine.
        self.batch["tasks"][1].update(issue=1, policy="aa.local.json")
        with self.assertRaisesRegex(ValueError, "same issue"):
            self.load()

    def test_real_demo_isolated_and_reusable_only_in_new_directory(self):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(parallel.main(["demo", "--out", str(self.out)]), 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report, factory.read(self.out / "summary.json"))
        self.assertEqual(report["mode"], "demo")
        self.assertEqual(report["request_ceiling"], 0)
        self.assertEqual([r["id"] for r in report["tasks"]], ["greet-blank", "greet-padding"])
        for row in report["tasks"]:
            self.assertEqual(row["status"], "passed")
            evidence = factory.read(self.out / row["evidence"])
            self.assertEqual(row["evidence_sha256"], factory.digest(evidence))
            self.assertEqual(evidence["mode"], "demo")
            self.assertIn("simulated", (self.out / row["log"]).read_text())
        with redirect_stderr(StringIO()):
            self.assertEqual(parallel.main(["demo", "--out", str(self.out)]), 2)
        self.assertEqual(factory.read(self.out / "summary.json"), report)

    def test_pool_bounds_and_preserves_order(self):
        self.add_job("cc", 3, "org/third")
        self.add_job("dd", 4, "org/fourth")
        self.batch["request_limit"] = 12
        gate = threading.Barrier(2, timeout=4)
        workers = set()

        def concurrent(job, target):
            workers.add(threading.get_ident())
            gate.wait()
            return {"status": "passed"}

        with patch("tools.parallel.execute", side_effect=concurrent):
            result = parallel.run(*self.load(), self.out)
        self.assertEqual(len(workers), 2)
        self.assertEqual([row["id"] for row in result["tasks"]], ["aa", "bb", "cc", "dd"])
        self.assertEqual([row["status"] for row in result["tasks"]], ["passed"] * 4)

    def test_stop_on_failure_and_keep_private_log(self):
        self.batch["workers"] = 1
        self.save()

        def fake(command, **kwargs):
            self.assertIn("build", command)
            self.assertNotIn("draft", command)
            self.assertEqual(command[command.index("--approve") + 1], "c" * 64)
            self.assertNotIn("shell", kwargs)
            kwargs["stdout"].write(b"private diagnostic")
            return subprocess.CompletedProcess(command, 1)

        output = StringIO()
        with patch("tools.parallel.subprocess.run", side_effect=fake) as launch, redirect_stdout(output):
            self.assertEqual(parallel.main([str(self.path), "--run", "--out", str(self.out)]), 1)
            launch.assert_called_once()
        rows = json.loads(output.getvalue())["tasks"]
        self.assertEqual([row["status"] for row in rows], ["failed", "skipped"])
        self.assertNotIn("private diagnostic", output.getvalue())
        self.assertEqual((self.out / rows[0]["log"]).read_bytes(), b"private diagnostic")
        self.assertFalse((self.out / rows[1]["id"]).exists())

    def test_output_must_be_new_even_if_target_is_a_dangling_link(self):
        other = self.root / "outside"
        self.out.symlink_to(other, target_is_directory=True)
        with patch("tools.parallel.execute") as worker, redirect_stderr(StringIO()):
            self.assertEqual(parallel.main(["demo", "--out", str(self.out)]), 2)
            worker.assert_not_called()
            self.assertFalse(other.exists())

    def test_policy_drift(self):
        jobs, _, _ = self.load()
        self.out.mkdir()
        (self.root / "probe.py").write_text("different")
        with patch("tools.parallel.subprocess.run") as child:
            result = parallel.execute(jobs[0], self.out)
            self.assertEqual(result["status"], "failed")
            self.assertIn("policy", result["error"])
            child.assert_not_called()

    def test_missing_or_tampered_evidence_blocks_results(self):
        job = self.load()[0][0]
        self.out.mkdir()
        with patch("tools.parallel.subprocess.run", return_value=subprocess.CompletedProcess([], 0)):
            row = parallel.execute(job, self.out)
            self.assertEqual(row["status"], "failed")
            self.assertIn("evidence", row["error"])
        demo = parallel.demo_jobs()[0]
        folder = self.out / demo.id
        self.assertEqual(parallel.execute(demo, self.out)["status"], "passed")
        with self.assertRaises(ValueError):
            parallel.validate_evidence(job, folder)
        initial = factory.read(folder / "evidence.json")
        with patch("factory.read", return_value=initial | {"reviews": {}}):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                parallel.validate_evidence(demo, folder)
        (folder / "change.diff").write_text("different")
        with self.assertRaises(ValueError):
            parallel.validate_evidence(demo, folder)

    def test_live_build_request_contract_without_network(self):
        cfg = factory.policy(self.root / "aa.local.json")
        snap = dict(base="abc", number=1, files={factory.SAMPLE: "original\n"}, body=factory.EXAMPLE)
        checks = [dict(state=s, check=c, exit=n) for s, c, n in (
            ("base", "regression", 0), ("base", "acceptance", 1),
            ("candidate", "regression", 0), ("candidate", "acceptance", 0))]
        self.batch["tasks"][0]["approval"] = factory.digest(snap)
        job = self.load()[0][0]
        self.out.mkdir()
        answers = [{"files": [{"path": factory.SAMPLE, "content": factory.FIX}]},
                   {"pass": True, "reason": "checked"}, {"pass": True, "reason": "checked again"}]

        def run_build(command, **kwargs):
            cli = command[command.index(str(parallel.ROOT / "factory.py")):]
            with patch.object(sys, "argv", cli), redirect_stdout(StringIO()):
                factory.main()
            return subprocess.CompletedProcess(command, 0)

        with patch("tools.parallel.subprocess.run", side_effect=run_build), patch("factory.api") as api, \
             patch("factory.snapshot", return_value=snap), patch("factory.verify", return_value=checks), \
             patch("factory.model", side_effect=answers) as model:
            result = parallel.execute(job, self.out)
            self.assertEqual(result["status"], "passed")
            self.assertEqual(model.call_count, parallel.CALLS_PER_BUILD)
            self.assertEqual(factory.read(self.out / result["evidence"])["repo"], cfg["repo"])
            api.assert_not_called()


if __name__ == "__main__":
    unittest.main()
