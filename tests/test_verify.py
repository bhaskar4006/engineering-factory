"""Release guardrails for the manual verification command and developer guide."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

import factory
import verify


class Verification(unittest.TestCase):
    def test_opt_in_and_skip_accounting(self):
        buf = StringIO()
        with patch("verify.tests", return_value="fixture"), patch("verify.skills") as skills, \
             patch("verify.docker") as docker, redirect_stdout(buf):
            self.assertEqual(verify.main(["--json"]), 0)
        self.assertEqual([r["status"] for r in json.loads(buf.getvalue())["checks"]], ["PASS", "SKIPPED", "SKIPPED"])
        skills.assert_not_called()
        docker.assert_not_called()

    def test_failure_preserved_when_other_tools_pass(self):
        buf = StringIO()
        with patch("verify.tests", return_value="fixture"), patch("verify.skills", side_effect=ValueError("no CLI")), \
             patch("verify.docker", return_value="ok") as check, redirect_stdout(buf):
            self.assertEqual(verify.main(["--docker", "--claude"]), 1)
        self.assertIn("FAIL", buf.getvalue())
        check.assert_called_once()

    def test_require_wrong_patch_to_fail_for_specific_reason(self):
        ok = [dict(exit=n) for n in (0, 1, 0, 0)]
        for second in (ok, factory.Stop("Docker timeout")):
            with patch("factory.verify", side_effect=[ok, second]), self.assertRaises((factory.Stop, ValueError)):
                verify.docker()
        reason = "candidate acceptance failed: FAIL: changed nonblank input"
        with patch("factory.verify", side_effect=[ok, factory.Stop(reason)]):
            self.assertIn("rejected", verify.docker())

    def test_no_credentials_in_validator_environment(self):
        env = verify.clean_env("/tmp")
        self.assertFalse(any(k.endswith(("TOKEN", "API_KEY", "AUTH")) for k in env))

    def test_internal_links(self):
        root = verify.ROOT
        for path in [*root.glob("*.md"), *root.glob("docs/*.md"), *root.glob("examples/**/*.md"),
                     *root.glob("benchmarks/*.md"), *root.glob("tools/*.md"), *root.glob("tests/*.md")]:
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf8")):
                if link.startswith(("https://", "#")):
                    continue
                file = (path.parent / link.split("#", 1)[0]).resolve()
                with self.subTest(source=path.name, link=link):
                    self.assertTrue(file.is_relative_to(root) and file.is_file())

    def test_checked_in_demo_ledger(self):
        import csv
        path = Path(__file__).resolve().parents[1] / "examples/iterations/ci/rounds.csv"
        rows = list(csv.DictReader(path.read_text(encoding="utf8").splitlines()))
        self.assertEqual(len(rows), 40)
        self.assertEqual(len({(r["startup_ms"], r["tail_pct"], r["solver"]) for r in rows}), 40)


if __name__ == "__main__":
    unittest.main()
