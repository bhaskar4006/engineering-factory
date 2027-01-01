"""Check GitHub heading slugs and links in Markdown and HTML navigation."""
from contextlib import redirect_stdout
from io import StringIO
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from tools import check_links


class SlugTest(unittest.TestCase):
    def test_em_dash_leaves_double_hyphen(self):
        self.assertEqual(
            check_links.slug("Experiment 1 \u2014 improve a working baseline"),
            "experiment-1--improve-a-working-baseline")

    def test_middle_dot_leaves_double_hyphen(self):
        self.assertEqual(check_links.slug("Session A \u00b7 Checkout"),
                         "session-a--checkout")

    def test_punctuation_dropped_spaces_hyphenated(self):
        self.assertEqual(check_links.slug("What's new: v2.0?"),
                         "whats-new-v20")

    def test_duplicate_headings_get_suffixes(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "page.md"
            page.write_text("# Notes\n\n## Notes\n\n## Notes\n",
                            encoding="utf8")
            self.assertEqual(check_links.anchors(page),
                             {"notes", "notes-1", "notes-2"})


class NavigationTests(unittest.TestCase):
    def check(self, readme, guide):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            (root / "README.md").write_text(readme, encoding="utf8")
            (root / "docs/guide.md").write_text(guide, encoding="utf8")
            output = StringIO()
            with patch.object(check_links, "ROOT", root), redirect_stdout(output):
                status = check_links.main()
            return status, output.getvalue()

    def test_missing_file_and_fragment_keep_source_line_numbers(self):
        status, output = self.check(
            '```html\n<a href="example.md">example</a>\n```\n'
            '<a href="renamed.md">tutorial</a> [Guide](docs/guide.md)\n',
            '# Setup\n<a class="nav" href="#gone">start</a>\n',
        )
        self.assertEqual(status, 1)
        self.assertIn("README.md:4: missing file renamed.md", output)
        self.assertIn("docs/guide.md:2: missing anchor #gone", output)
        self.assertIn("3 internal links checked in 2 files, 0 external links not fetched, 2 broken", output)

    def test_relative_links_anchors_and_external_counts(self):
        status, output = self.check(
            "# Home\n<a\n href='docs/guide.md#setup--guide'>Guide</a> <a href='#home'>Home</a>\n"
            '<a href="https://example.invalid">Web</a> <a name="top"></a>\n'
            '<a href="//example.invalid">Site</a>\n',
            '# Setup \u2014 guide\n<a href="../README.md#top">Back</a> [Home](../README.md)\n'
            '<!-- <a href="old.md">old</a> -->\n`<a href="sample.md">`\n',
        )
        self.assertEqual(status, 0, output)
        self.assertIn("4 internal links checked in 2 files, 2 external links not fetched, 0 broken", output)



import io

class CheckLinksTests(unittest.TestCase):
    def check(self, readme, guide=""):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "docs").mkdir()
            (root / "README.md").write_text(readme, encoding="utf8")
            (root / "docs/guide.md").write_text(guide, encoding="utf8")
            output = io.StringIO()
            with patch.object(check_links, "ROOT", root), redirect_stdout(output):
                status = check_links.main()
            return status, output.getvalue()



    def test_missing_anchor_on_existing_file(self):
        status, output = self.check("[Setup](docs/guide.md#setup)", "# Intro")
        self.assertEqual(status, 1)
        self.assertIn("README.md:1: missing anchor docs/guide.md#setup", output)

    def test_duplicate_headings_use_numbered_anchors(self):
        status, output = self.check(
            "[First](docs/guide.md#setup) [Second](docs/guide.md#setup-1)",
            "# Setup\n## Setup\n",
        )
        self.assertEqual(status, 0, output)
        self.assertIn("2 internal links checked", output)

    def test_fenced_examples_do_not_count(self):
        status, output = self.check("```md\n[Demo](missing.md)\n```\n")
        self.assertEqual(status, 0)
        self.assertIn("0 internal links checked", output)

    def test_external_links_are_counted_without_network_access(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError("DNS lookup")), \
                patch("socket.socket.connect", side_effect=AssertionError("connection")):
            status, output = self.check("[External](https://example.invalid)")
        self.assertEqual(status, 0)
        self.assertIn("1 external links not fetched", output)

if __name__ == "__main__":
    unittest.main()
