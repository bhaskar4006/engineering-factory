from html.parser import HTMLParser
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

import factory
import start


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs)["href"])


class FirstRun(unittest.TestCase):
    def test_local_practice_runs_real_named_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            exercise = shutil.copytree(start.ROOT / "examples/greeter", Path(tmp) / "greeter")
            impl = exercise / "src/greeter.py"
            guide = (start.ROOT / "docs/day-one.md").read_text(encoding="utf8")

            def check(count, failure=None, *, explicit=True):
                args = ["-s", "tests"] if explicit else []
                proc = subprocess.run([sys.executable, "-B", "-s", "-E", "-m", "unittest",
                                       "discover", *args, "-v"], cwd=exercise,
                                      capture_output=True, text=True, timeout=15)
                self.assertEqual(proc.returncode, int(bool(failure)), proc.stderr)
                self.assertIn(f"Ran {count} test", proc.stderr)
                self.assertIn("test_regular_name", proc.stderr)
                if failure:
                    self.assertIn(f"FAIL: {failure}", proc.stderr)
                    self.assertIn("failures=1", proc.stderr)

            check(1, explicit=False)
            check(1)
            cases = '''import unittest
from src.greeter import greet

class Display(unittest.TestCase):
    def test_blank(self):
        self.assertEqual(greet("   "), "Hello, Guest!")

    def test_padding(self):
        self.assertEqual(greet(" Ada "), "Hello,  Ada !")
'''
            self.assertIn(cases, guide)
            (exercise / "tests/test_display.py").write_text(cases, encoding="utf8")
            check(3, "test_blank")
            wrong = 'name = name.strip() or "Guest"'
            self.assertIn(wrong, guide)
            impl.write_text(impl.read_text().replace("    return", f"    {wrong}\n    return"))
            check(3, "test_padding")
            self.assertIn(factory.FIX.strip(), guide)
            impl.write_text(factory.FIX)
            check(3)

    def test_entrypoint_is_repeatable_and_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "with spaces"
            index = start.rehearse(out)
            parser = Links()
            parser.feed(index.read_text(encoding="utf8"))
            self.assertIn("map.html", parser.links)
            html = index.read_text(encoding="utf8")
            self.assertEqual(html.count('class="pill miss"'), 4)
            self.assertEqual(html.count('class="pill"'), 12)
            self.assertIn("·Ada·", html)
            self.assertIn("name.strip()", html)
            self.assertNotIn("__LINKS__", html)
            self.assertNotIn("<script", html)
            self.assertIn("agent/attempt-2.diff", parser.links)
            self.assertGreaterEqual(len(parser.links), 9)
            for link in parser.links:
                path = (out / link).resolve()
                self.assertTrue(path.is_relative_to(out.resolve()))
                self.assertGreater(path.stat().st_size, 0)
            self.assertIn("discard", (out / "agent.txt").read_text(encoding="utf8"))
            self.assertIn("HOLD", (out / "decision.json").read_text(encoding="utf8"))
            bad = out / 'agent/trials.jsonl'
            rows = [json.loads(r) for r in bad.read_text().splitlines()]
            rows[2]['passed'] = [0, 1, 3]
            bad.write_text('\n'.join(map(json.dumps, rows)))
            with self.assertRaisesRegex(RuntimeError, 'changed'):
                start.render_lesson(out / 'agent', '')
            with self.assertRaises(FileExistsError):
                start.rehearse(out)
