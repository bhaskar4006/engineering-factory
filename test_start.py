from html.parser import HTMLParser
from pathlib import Path
import json
import tempfile
import unittest

import start


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs)["href"])


class FirstRun(unittest.TestCase):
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
