"""CI contract for the factory-review diff-mode fixtures.

Agent behavior is not deterministic, so CI checks fixture integrity and
the skill text contract only; the done-when eval protocol lives in
examples/review-diff/README.md.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "examples/review-diff"


def diff_files(text):
    return re.findall(r"^diff --git a/(\S+) b/\S+$", text, re.M)


class ReviewDiffFixturesTest(unittest.TestCase):
    def test_fixtures_exist_and_parse(self):
        for name in ("goal.md", "planted.diff", "clean.diff",
                     "expected.md", "README.md"):
            self.assertTrue((FIXTURES / name).is_file(), name)
        planted = (FIXTURES / "planted.diff").read_text()
        clean = (FIXTURES / "clean.diff").read_text()
        self.assertEqual(diff_files(planted), ["pricing.py", "test_pricing.py"])
        self.assertEqual(diff_files(planted), diff_files(clean))

    def test_expected_names_three_planted_mistakes(self):
        expected = (FIXTURES / "expected.md").read_text()
        self.assertIn("exactly three planted mistakes", expected)
        for marker in ("Boundary", "Order of operations",
                       "Test that cannot fail"):
            self.assertIn(marker, expected)

    def test_skill_text_contract(self):
        skill = (ROOT / "skills-src/factory-review/SKILL.md").read_text()
        for phrase in ("Diff mode", "fresh session", "goal and the diff only",
                       "untrusted", "Never approve, merge, or edit"):
            self.assertIn(phrase, skill)


if __name__ == "__main__":
    unittest.main()
