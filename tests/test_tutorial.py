"""Check the first lesson, skill directory and offline examples."""
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit
from xml.etree import ElementTree

import practice

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class Page(HTMLParser):
    def __init__(self, data):
        super().__init__()
        self.targets = []
        self.feed(data.decode())
        self.close()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in {"href", "src"}:
                self.targets.append((tag, value))


class Tutorial(unittest.TestCase):
    def test_guide_index(self):
        index = read("docs/README.md")
        for doc in DOCS.glob("*.md"):
            if doc.name != "README.md":
                self.assertIn(f"]({doc.name})", index)
                self.assertIn("](README.md)", read(doc), doc.name)

    def test_linked_exercises_cover_the_installed_roles(self):
        lesson = read("docs/tutorial.md")
        for pattern in (".*/skills/factory-*/SKILL.md", ".*/agents/factory-*.*", "portable/*.md",
                        ".agents/skills/factory-*/agents/openai.yaml"):
            files = list(ROOT.glob(pattern))
            self.assertTrue(files)
            for path in files:
                self.assertIn(f"](../{path.relative_to(ROOT).as_posix()})", lesson)
        for path in (ROOT / ".agents/skills").glob("factory-*"):
            for client in (".agents", ".claude", ".kiro"):
                self.assertTrue((ROOT / client / "skills" / path.name / "SKILL.md").is_file())
            self.assertRegex(lesson, rf"(?m)^[$/]{re.escape(path.name)} ")

    def test_one_starting_point(self):
        readme = read("README.md")
        lesson = read("docs/tutorial.md")
        self.assertIn("](docs/tutorial.md#2-give-the-coordinator-one-goal)", readme)
        self.assertIn("## 2. Give the coordinator one goal", lesson)
        self.assertIn("$factory-goal " + practice.CHECKOUT, lesson)
        self.assertNotIn(practice.CHECKOUT, readme)
        self.assertNotIn("examples/sessions/checkout/", readme)
        for page, body in (("README.md", readme), ("docs/tutorial.md", lesson)):
            for term in ("Herdr", "Claude Code", "Codex", "Kiro"):
                self.assertIn(term, body, page)

    def test_cover_opens_the_first_lesson(self):
        cover = "docs/images/development-cycle.svg"
        self.assertIn(f'<a href="docs/tutorial.md"><img src="{cover}"', read("README.md"))
        self.assertEqual(ElementTree.parse(ROOT / cover).getroot().tag, "{http://www.w3.org/2000/svg}svg")

    def test_examples_open_without_remote_assets(self):
        for example in ("sessions/index.html", "java-sqs/index.html", "contracts/index.html",
                        "iterations/report.html", "research/worksheet.html",
                        "iterations/sensitivity.html", "pipeline/demo.html"):
            path = ROOT / "examples" / example
            with self.subTest(example=example):
                for tag, value in Page(path.read_bytes()).targets:
                    url = urlsplit(value)
                    if url.scheme or url.netloc:
                        self.assertEqual((tag, url.scheme), ("a", "https"))
                    elif url.path:
                        target = (path.parent / url.path).resolve()
                        self.assertTrue(target.is_relative_to(ROOT) and target.is_file(), value)


if __name__ == "__main__":
    unittest.main()
