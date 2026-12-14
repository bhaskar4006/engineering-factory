"""Exercise the two-project starter without a provider or project runtime."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import practice
import skills


class Practice(unittest.TestCase):
    def test_each_client_gets_its_own_two_isolated_goals(self):
        for client, prefix in (("codex", "$"), ("claude", "/"), ("kiro", "/")):
            with self.subTest(client=client), TemporaryDirectory() as temp:
                with patch.object(practice.tempfile, "tempdir", temp):
                    first, second = practice.prepare(client), practice.prepare(client)
                self.assertNotEqual(first, second)
                self.assertEqual(first.parent, Path(temp).resolve())
                self.assertEqual({p.name for p in first.iterdir()}, {"checkout", "orders"})
                output = StringIO()
                with redirect_stdout(output):
                    practice.instructions(first, client)
                lines = output.getvalue().splitlines()
                self.assertEqual([s for s in lines if "factory-goal" in s], [
                    f"{prefix}factory-goal {practice.CHECKOUT}",
                    f"{prefix}factory-goal {practice.ORDERS}",
                ])
                for project, (folder, names, _) in practice.PROJECTS.items():
                    path = first / project
                    self.assertIn(str(path), output.getvalue())
                    existing = {p.relative_to(path).as_posix() for p in path.rglob("*") if p.is_file()}
                    self.assertEqual(existing, set(names) | set(skills.members(client, goal_only=True)))
                    self.assertEqual({}, skills.plan(path, client, goal_only=True))
                    for name in names:
                        self.assertEqual((path / name).read_bytes(), (skills.ROOT / folder / name).read_bytes())
                (first / "checkout/coupon.mjs").write_text("local edit", encoding="utf8")
                unchanged = (skills.ROOT / "examples/sessions/checkout/coupon.mjs").read_bytes()
                self.assertEqual((second / "checkout/coupon.mjs").read_bytes(), unchanged)
                self.assertNotIn(b"local edit", unchanged)

    def test_never_auto_select_a_client_or_run_project_commands(self):
        with patch.object(practice.tempfile, "mkdtemp", side_effect=AssertionError):
            for client in ("", "all", "unrecognized"):
                with self.assertRaises(ValueError):
                    practice.prepare(client)

    def test_missing_or_linked_source_stops_before_creating_projects(self):
        with TemporaryDirectory() as d:
            testroot = Path(d).resolve()
            folder = testroot / "examples/sessions/checkout"
            folder.mkdir(parents=True)
            (testroot / "fake").write_text("fake")
            (folder / "coupon.mjs").symlink_to(testroot / "fake")
            with patch.object(skills, "ROOT", testroot), patch.object(
                    practice.tempfile, "mkdtemp", side_effect=AssertionError):
                with self.assertRaises(ValueError):
                    practice.prepare("kiro")
                (folder / "coupon.mjs").unlink()
                with self.assertRaises(ValueError):
                    practice.prepare("codex")
