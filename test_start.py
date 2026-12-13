from html.parser import HTMLParser
from pathlib import Path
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
            self.assertGreaterEqual(len(parser.links), 8)
            for link in parser.links:
                path = (out / link).resolve()
                self.assertTrue(path.is_relative_to(out.resolve()))
                self.assertGreater(path.stat().st_size, 0)
            self.assertIn("discard", (out / "agent.txt").read_text(encoding="utf8"))
            self.assertIn("HOLD", (out / "decision.json").read_text(encoding="utf8"))
            with self.assertRaises(FileExistsError):
                start.rehearse(out)
