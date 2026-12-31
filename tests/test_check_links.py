"""Check the same local destinations in Markdown and HTML navigation."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import check_links


class NavigationTests(unittest.TestCase):
    def check(self, readme, guide):
        with TemporaryDirectory() as directory:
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
            "# Home\n<a\n href='docs/guide.md#setup'>Guide</a> <a href='#home'>Home</a>\n"
            '<a href="https://example.invalid">Web</a> <a name="top"></a>\n'
            '<a href="//example.invalid">Site</a>\n',
            '# Setup\n<a href="../README.md#top">Back</a> [Home](../README.md)\n'
            '<!-- <a href="old.md">old</a> -->\n`<a href="sample.md">`\n',
        )
        self.assertEqual(status, 0, output)
        self.assertIn("4 internal links checked in 2 files, 2 external links not fetched, 0 broken", output)
