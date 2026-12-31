"""Link checker slugs must match GitHub heading anchors."""
import tempfile
import unittest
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


if __name__ == "__main__":
    unittest.main()
