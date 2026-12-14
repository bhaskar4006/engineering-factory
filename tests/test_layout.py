"""Exercise the public command paths, report templates and worktree examples."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tools import architecture, pipeline
from tests import suite_worker
import verify


ROOT = Path(__file__).resolve().parents[1]


class RepositoryLayout(unittest.TestCase):
    def test_test_discovery_uses_the_repository_root(self):
        self.assertEqual(ROOT, verify.ROOT)
        self.assertEqual(ROOT, suite_worker.ROOT)
        self.assertEqual(list(ROOT.glob("test_*.py")), [])
        self.assertTrue((ROOT / "tests" / "__init__.py").is_file())

    def test_templates_and_tools_share_the_same_checkout(self):
        self.assertEqual(architecture.ROOT, ROOT)
        self.assertEqual(pipeline.ROOT, ROOT)
        templates = ROOT / "tools" / "templates"
        self.assertEqual(architecture.TEMPLATE, templates / "architecture.html")
        for template in ("architecture.html", "pipeline.html", "start.html"):
            with self.subTest(template=template):
                self.assertTrue((templates / template).is_file())

    def test_worktree_examples_name_real_files(self):
        for name in ("worktrees.json", "worktrees-peer.json"):
            plan = json.loads((ROOT / "examples" / name).read_text(encoding="utf8"))
            for task in plan["tasks"]:
                for file in task["reads"] + task["writes"]:
                    with self.subTest(plan=name, file=file):
                        self.assertTrue((ROOT / file).is_file())

    def test_critical_commands_find_their_imports_outside_the_checkout(self):
        with TemporaryDirectory() as folder:
            for command in ("skills.py", "session.py", "factory.py", "tools/worktrees.py",
                            "tools/pipeline.py", "tools/review.py", "tools/iterate.py"):
                with self.subTest(command=command):
                    proc = subprocess.run([sys.executable, "-IB", str(ROOT / command), "--help"],
                                          cwd=folder, capture_output=True, text=True, timeout=15)
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertIn("usage:", proc.stdout)


if __name__ == "__main__":
    unittest.main()
