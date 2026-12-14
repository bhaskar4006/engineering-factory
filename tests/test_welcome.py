"""No Node or Go required for these checks. See examples/welcome for the live exercise."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.welcome import run
from tools import junit


def report(broken=None, names=run.CASES):
    cases = "".join(f'<testcase name="{name}" classname="test">' +
                    ('<failure/>' if name == broken else '') + '</testcase>' for name in names)
    return f'<testsuites>{cases}</testsuites>'.encode()


class ClientExercise(unittest.TestCase):
    def test_provider_snapshot_keeps_shape_and_exact_results(self):
        cases = json.loads(run.CONTRACT.read_text(encoding="utf8"))["cases"]
        answers = json.loads((run.HERE / "responses.json").read_text(encoding="utf8"))
        self.assertEqual(set(answers), set(run.FAILURE))
        self.assertEqual([r["args"][0].get("language") for r in cases], [None, "es", "xx"])
        for revision, rows in answers.items():
            misses = []
            for case, response, title in zip(cases, rows, run.CASES, strict=True):
                self.assertEqual(set(response), {"body", "content_type", "status"})
                self.assertEqual((response["status"], response["content_type"]), (200, "application/json"))
                self.assertEqual(list(response["body"]), ["message"])
                if case["expected"] != response["body"]:
                    misses.append(title)
            self.assertEqual(misses, [run.FAILURE[revision]] if run.FAILURE[revision] else [])

    def test_fails_if_named_loss_drifted_but_score_unchanged(self):
        xml = report(run.CASES[1])
        run.verify_report("baseline", 1, xml)
        for mode, code, data in (("regression", 1, xml), ("baseline", 0, xml),
                                 ("candidate", 0, report(names=["a", "b", "c"])),
                                 ("candidate", 0, b"<not-xml"), ("candidate", 0, b"")):
            with self.assertRaises(ValueError):
                run.verify_report(mode, code, data)

    def test_does_not_launch_on_other_responses_or_existing_output(self):
        with TemporaryDirectory() as base, patch.object(run.subprocess, "run") as execute:
            path = Path(base) / "other.json"
            path.write_bytes(b"{}")
            link = Path(base) / "symlink"
            link.symlink_to(run.HERE / "responses.json")
            for source in (path, link, Path(base)):
                with self.assertRaises(ValueError):
                    run.capture("node", source)
            with self.assertRaises(ValueError):
                run.main(["--out", base])
            execute.assert_not_called()

    def test_three_separate_synthetic_reports_handoff(self):
        def stub(command, *, cwd, env, **kwargs):
            self.assertEqual(set(env), {"HOME", "WELCOME_MODE"})
            self.assertEqual(str(cwd), env["HOME"])
            self.assertIn("--test-reporter=junit", command)
            self.assertEqual(command[-1], "client.test.mts")
            self.assertEqual((cwd / "welcome-behavior.json").read_bytes(), run.CONTRACT.read_bytes())
            lost = run.FAILURE[env["WELCOME_MODE"]]
            return subprocess.CompletedProcess(command, int(lost is not None), report(lost))

        with TemporaryDirectory() as base, patch.object(run.shutil, "which", return_value="/example/node"), \
                patch.object(run.subprocess, "run", side_effect=stub), redirect_stdout(StringIO()):
            out = Path(base) / "reports"
            self.assertEqual(run.main(["--out", str(out)]), 0)
            self.assertEqual(junit.compare(out / "baseline.xml", out / "regression.xml")[0], "REGRESSION")
            self.assertEqual(junit.compare(out / "baseline.xml", out / "candidate.xml")[0], "IMPROVED")
            self.assertFalse(any(f.stat().st_mode & 0o077 for f in out.iterdir()))
