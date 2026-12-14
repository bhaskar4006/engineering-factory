"""Keep the first lesson, skill directory and downloadable kit in sync."""
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path, PurePosixPath
import re
import unittest
from urllib.parse import urlsplit
from zipfile import ZipFile

import practice
from share import build

ROOT = Path(__file__).resolve().parent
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
            self.assertIn(path.name, read("docs/ideas.md"))
            self.assertRegex(lesson, rf"(?m)^[$/]{re.escape(path.name)} ")

    def test_one_starting_point(self):
        article = read("docs/ideas.md")
        self.assertIn(build.COVER, article.split("\n\n")[0])
        for page in ("README.md", "docs/ideas.md", "docs/tutorial.md", "docs/ideas.txt"):
            body = read(page)
            self.assertIn("$factory-goal " + practice.CHECKOUT, body, page)
            for term in ("Herdr", "Claude Code", "Codex", "Kiro"):
                self.assertIn(term, body, page)
        self.assertIn(build.COVER, read("README.md"))
        self.assertTrue(read("docs/ideas.txt").startswith(build.CREDIT + "\n"))

    def test_kit_matches_its_sources(self):
        refreshed = build.build()
        self.assertEqual(build.TEXT.read_bytes(), refreshed[build.TEXT])
        with ZipFile(build.ARCHIVE) as kit, ZipFile(BytesIO(refreshed[build.ARCHIVE])) as expected:
            self.assertEqual(kit.namelist(), expected.namelist())
            self.assertEqual(kit.read("linkedin-article.txt"), build.TEXT.read_bytes())
            self.assertIn(b"<main><img", kit.read("article.html"))
            for name in expected.namelist():
                self.assertEqual(kit.read(name), expected.read(name), name)
        posts = re.findall(r"```text\n(.+?)\n```", read("docs/figures.md"), re.S)
        self.assertEqual(len(posts), 3)
        for post in posts:
            self.assertIn(post, read("share/posts.txt"))

    def test_extracted_kit_opens_without_remote_assets(self):
        with ZipFile(build.ARCHIVE) as kit:
            names = set(kit.namelist())
            seen = set()
            todo = ["index.html"]
            while todo:
                current = todo.pop()
                if current in seen:
                    continue
                seen.add(current)
                for tag, value in Page(kit.read(current)).targets:
                    url = urlsplit(value)
                    if url.scheme or url.netloc:
                        self.assertEqual((tag, url.scheme), ("a", "https"))
                        if value.startswith(build.WEB):
                            self.assertTrue((ROOT / value.split("#")[0][len(build.WEB):]).is_file(), value)
                        continue
                    target = PurePosixPath(current).parent / url.path
                    self.assertNotIn("..", target.parts)
                    self.assertIn(str(target), names)
                    if target.suffix == ".html":
                        todo.append(str(target))
            self.assertEqual(seen, {n for n in names if n.endswith(".html")})


if __name__ == "__main__":
    unittest.main()
