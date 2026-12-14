"""The local speed option must preserve the acceptance contract and order."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import factory as f


class LocalConcurrency(unittest.TestCase):
    def setUp(self):
        self.cfg = f.policy(f.ROOT / "pilot.json")
        self.snap = {"files": {p: (f.ROOT / p).read_text() for p in self.cfg["files"]}}
        self.changed = {f.SAMPLE: f.FIX}

    def test_real_fixture_verdict_and_intended_failure_agree(self):
        for jobs in (1, 2):
            with self.subTest(jobs=jobs):
                rows = f.verify(self.cfg, self.snap, self.changed, True, jobs=jobs)
                self.assertEqual([(r['state'], r['check'], r['exit']) for r in rows],
                                 [('base', 'regression', 0), ('base', 'acceptance', 1),
                                  ('candidate', 'regression', 0), ('candidate', 'acceptance', 0)])
                bad = {f.SAMPLE: f.FIX.replace("{name}", "{name.strip()}")}
                with self.assertRaisesRegex(f.Stop, "changed nonblank input"):
                    f.verify(self.cfg, self.snap, bad, True, jobs=jobs)

    def test_pair_overlaps_and_candidate_waits_for_both_base_results(self):
        active = threading.Barrier(2, timeout=5)
        completed = []
        lock = threading.Lock()

        def run(config, files, kind, host):
            is_base = files[f.SAMPLE] != f.FIX
            active.wait()
            with lock:
                if is_base:
                    completed.append(kind)
                else:
                    self.assertEqual(set(completed), {"regression", "acceptance"})
            if kind == "regression":
                return 0, "Ran 3 tests in 1s"
            return (1, config["failure"]) if is_base else (0, config["success"])

        with patch("factory.run_check", side_effect=run) as call:
            result = f.verify(self.cfg, self.snap, self.changed, jobs=2)
            self.assertEqual([r["exit"] for r in result], [0, 1, 0, 0])
            self.assertEqual(call.call_count, 4)

    def test_failed_base_does_not_start_candidate(self):
        for workers in (1, 2):
            calls = []

            def bad(cfg, files, kind, host):
                self.assertEqual(self.snap["files"], files)
                calls.append(kind)
                if kind == "acceptance":
                    return 1, cfg["failure"]
                return 0, "Ran 0 tests in 0s"

            with patch("factory.run_check", side_effect=bad), self.assertRaisesRegex(f.Stop, "positive"):
                f.verify(self.cfg, self.snap, self.changed, jobs=workers)
            self.assertIn("regression", calls)
            if workers == 1:
                self.assertEqual(calls, ["regression"])

    def test_runner_error_never_admits_candidate_or_changes_receipt_authority(self):
        def fail(value):
            if value == 2:
                raise OSError("interrupted")
            return value
        with self.assertRaises(OSError):
            f.paired(fail, (1, 2), 2)
        for jobs in (True, 0, 3, 100):
            with self.assertRaises(f.Stop):
                f.paired(fail, (1, 2), jobs)

    def test_cli_receipt_and_design_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            file = temp / "candidate" / f.SAMPLE
            file.parent.mkdir(parents=True)
            file.write_text(f.FIX)
            original = f.run_check

            def host_fixture(cfg, files, kind, host):
                self.assertFalse(host)
                return original(cfg, files, kind, True)

            for workers in (1, 2):
                output = temp / str(workers)
                argv = ["factory.py", "check", str(f.ROOT), str(temp / "candidate"), "--out", str(output),
                        "--jobs", str(workers), "--design", str(f.ROOT / "examples/design.json")]
                with patch.object(sys, "argv", argv), patch("factory.run_check", side_effect=host_fixture) as check, \
                        patch("factory.model", side_effect=AssertionError), redirect_stdout(StringIO()):
                    f.main()
                self.assertEqual(check.call_count, 6)
                data = json.loads((output / "evidence.json").read_text())
                self.assertEqual(data["mode"], "local")
                self.assertNotIn("reviews", data)
                self.assertEqual(data["design"]["candidate_passed"], [0, 1, 2, 3])
                self.assertEqual(data["design"]["baseline_passed"], [0, 3])
