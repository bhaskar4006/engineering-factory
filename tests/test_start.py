from html.parser import HTMLParser
from pathlib import Path
import base64
import hashlib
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
    def test_worksheet_is_local_and_has_one_pinned_script(self):
        html = (start.ROOT / "examples/research/worksheet.html").read_text(encoding="utf8")
        self.assertEqual(html.count("<script"), 1)
        code = html.split("<script>")[1].split("</script>")[0]
        digest = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
        self.assertIn("default-src 'none'", html)
        self.assertIn(f"script-src 'sha256-{digest}'", html)
        self.assertIn("form-action 'none'", html)
        for term in ("fetch(", "XMLHttpRequest", "localStorage", "sessionStorage", "indexedDB"):
            self.assertNotIn(term, code)

    def test_feature_cards_require_supporting_evidence(self):
        trial = {"demo": True, "decision": "DISCUSS", "holdout": {"median_gain_pct": 7.82, "builds": 14},
                 "trials": [{}, {}]}
        item = {"number": 218, "status": "Deployed", "sha": "a" * 40, "release": "b" * 40}
        record = {"mode": "demo", "changes": [item], "target": "production"}
        cards = start.next_steps(trial, record)
        for phrase in ("2 test schedules", "14 new simulated builds", "7.8%", "#218"):
            self.assertIn(phrase, cards)
        for edit in ({"mode": "live"}, {"changes": []}, {"target": "staging"},
                     {"changes": [item | {"status": "Failed"}]}, {"changes": [item | {"sha": item["release"]}]}):
            with self.assertRaises(RuntimeError):
                start.next_steps(trial, record | edit)
        for edit in ({"demo": False}, {"decision": "KEEP"}, {"holdout": {"median_gain_pct": -2}}):
            with self.assertRaises(RuntimeError):
                start.next_steps(trial | edit, record)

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
            self.assertIn("goal.html", parser.links)
            self.assertIn("coupon.html", parser.links)
            self.assertEqual((out / "coupon.html").read_bytes(),
                             (start.ROOT / "examples/contracts/index.html").read_bytes())
            self.assertEqual((out / "goal.html").read_bytes(),
                             (start.ROOT / "examples/sessions/index.html").read_bytes())
            html = index.read_text(encoding="utf8")
            self.assertEqual(html.count('class="pill miss"'), 4)
            self.assertEqual(html.count('class="pill"'), 12)
            self.assertIn("·Ada·", html)
            self.assertIn("name.strip()", html)
            self.assertNotIn("__LINKS__", html)
            self.assertNotIn("__FEATURED__", html)
            self.assertIn("Fix B breaks a valid name.", html)
            self.assertIn("12 new simulated builds", html)
            self.assertIn("23.6%", html)
            self.assertIn("delivery/index.html", parser.links)
            self.assertIn("research.txt", parser.links)
            self.assertIn("stopping.html", parser.links)
            self.assertIn("worksheet.html", parser.links)
            self.assertEqual((out / "worksheet.html").read_bytes(),
                             (start.ROOT / "examples/research/worksheet.html").read_bytes())
            self.assertEqual((out / "stopping.html").read_bytes(),
                             (start.ROOT / "examples/iterations/report.html").read_bytes())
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
