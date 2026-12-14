"""JUnit input contract tests. Synthetic reports only, no test runner dependency."""
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import junit as j


def suite(body, attrs=""):
    return f'<testsuite name="private-suite" {attrs}>{body}</testsuite>'


def case(name="private-test", result="", cls="private-class"):
    return f'<testcase classname="{cls}" name="{name}">{result}</testcase>'


class Reports(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.base = self.root / "secret-baseline-file.xml"
        self.candidate = self.root / "secret-candidate-file.xml"
        self.base.write_text(suite(case()))

    def cli(self, *args, status=0):
        text = io.StringIO()
        with redirect_stdout(text), redirect_stderr(text):
            code = j.main(list(map(str, args)))
        self.assertEqual(code, status, text.getvalue())
        return text.getvalue()

    def invalid(self, data):
        self.candidate.write_bytes(data if isinstance(data, bytes) else data.encode())
        text = self.cli("compare", self.base, self.candidate, "--details", status=2)
        self.assertIn("INVALID", text)
        self.assertNotIn("private-", text)
        self.assertNotIn("secret-", text)

    def test_demo_and_canonical_examples(self):
        text = self.cli("demo")
        for file, verdict, code in (("regression", "REGRESSION", 1), ("missing", "INCOMPLETE", 3),
                                    ("fixed", "IMPROVED", 0)):
            self.assertIn(verdict, text)
            self.assertIn(verdict, self.cli("compare", j.EXAMPLES / "base.xml",
                                            j.EXAMPLES / (file + ".xml"), status=code))
        self.assertNotIn("Greeting", text)

    def test_equal_score_can_lose_a_pass(self):
        verdict, groups, before, after = j.compare(j.EXAMPLES / "base.xml", j.EXAMPLES / "regression.xml")
        self.assertEqual((before["passed"], after["passed"]), (2, 2))
        self.assertEqual(verdict, "REGRESSION")
        self.assertEqual({key[-1] for key in groups["newly_broken"]}, {"preserve padding"})
        self.assertEqual({key[-1] for key in groups["fixed"]}, {"blank fallback"})

    def test_identity_includes_all_ancestors_class_name_and_case_name(self):
        one, two = case("same", cls="A"), case("same", cls="B")
        a = '<testsuite name="a">' + one + two + '</testsuite>'
        b = '<testsuite name="b">' + one + '</testsuite>'
        self.base.write_text(suite(a+b, 'tests="3"'))
        self.candidate.write_text(suite(b+a))
        self.assertEqual(j.compare(self.base, self.candidate)[0], "PRESERVED")
        self.candidate.write_text(suite((a+b).replace('name="a"', 'name="c"')))
        verdict, groups, *_ = j.compare(self.base, self.candidate)
        self.assertEqual(verdict, "INCOMPLETE")
        self.assertEqual((len(groups["new"]), len(groups["missing"])), (2, 2))

    def test_no_credit_for_dropped_failure_or_renamed_case(self):
        self.base.write_text(suite(case() + case("bug", "<failure/>")))
        self.candidate.write_text(suite(case() + case("added")))
        verdict, groups, *_ = j.compare(self.base, self.candidate)
        self.assertEqual(verdict, "INCOMPLETE")
        self.assertEqual(len(groups["fixed"]), 0)
        self.assertEqual(len(groups["new"]), 1)
        self.assertEqual(len(groups["missing"]), 1)

    def test_flaky_skipped_or_errored_baseline_cannot_claim_improvement(self):
        self.candidate.write_text(suite(case()))
        for status in ("<skipped/>", "<error/>", "<flakyError/>", "<rerunFailure/>"):
            self.base.write_text(suite(case(result=status)))
            verdict, groups, *_ = j.compare(self.base, self.candidate)
            self.assertEqual(verdict, "INCOMPLETE")
            self.assertEqual(len(groups["unresolved"]), 1)

    def test_failures_and_newly_skipped(self):
        for outcome, verdict, group in (("<failure/>", "REGRESSION", "newly_broken"),
                                        ("<error/>", "REGRESSION", "newly_broken"),
                                        ("<skipped/>", "INCOMPLETE", "newly_skipped"),
                                        ("<flakyFailure/>", "INCOMPLETE", "unresolved")):
            self.candidate.write_text(suite(case(result=outcome)))
            actual, groups, *_ = j.compare(self.base, self.candidate)
            self.assertEqual(verdict, actual)
            self.assertEqual(len(groups[group]), 1)
        self.candidate.write_text(suite(case() + case("added", "<failure/>")))
        verdict, groups, *_ = j.compare(self.base, self.candidate)
        self.assertEqual(verdict, "UNRESOLVED")
        self.assertEqual(groups["new"], groups["unresolved"])

    def test_empty_reports_cannot_pass(self):
        for xml in ("<testsuites/>", suite("", 'tests="0"')):
            self.candidate.write_text(xml)
            self.assertEqual(j.compare(self.base, self.candidate)[0], "INCOMPLETE")
            self.assertEqual(j.compare(self.candidate, self.base)[0], "INCOMPLETE")

    def test_node_direct_cases_and_comments(self):
        body = ('<testsuites><testcase name="one" classname="test" file="/private-source.js"/>'
                '<testcase name="two" classname="test" failure="private-failure"><failure message="oops"/>'
                '</testcase><testcase name="three" classname="test"><skipped type="todo"/></testcase>'
                '<!-- tests 3 --><!-- suites 0 --><!-- pass 1 --><!-- fail 1 --><!-- cancelled 0 -->'
                '<!-- skipped 0 --><!-- todo 1 --><!-- duration_ms 30.5 --></testsuites>')
        self.base.write_text(body)
        self.assertEqual(sorted(j.read(self.base).values()), ["failed", "passed", "skipped"])
        for value in ("pass 2", "cancelled 1", "todo 0", "tests unknown", "tests 3 --><!-- tests 3"):
            self.invalid(body.replace("tests 3", value))

    def test_node_nested_suites_and_hidden_parent(self):
        data = ('<testsuites><testsuite name="parent" disabled="0" errors="0" failures="0" tests="2">'
                '<testsuite name="nested" tests="1">' + case("a") + '</testsuite>' + case("b") +
                '</testsuite><!-- tests 2 --><!-- suites 2 --></testsuites>')
        self.candidate.write_text(data)
        self.assertEqual(len(j.read(self.candidate)), 2)
        self.invalid(data.replace("tests 2", "tests 3"))
        self.invalid('<testsuites><testcase classname="test" name="private-file.test.cjs"/></testsuites>')

    def test_pytest_shape_and_ignore_output(self):
        self.base.write_text('<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" '
                             'tests="2" failures="1" errors="0" skipped="0" hostname="private-machine" '
                             'timestamp="2026-01-01T00:00:01Z" time="0.04"><properties><property name="k" '
                             'value="private-secret"/></properties><testcase file="private-path" line="9" '
                             'classname="TestThing" name="works" time="0.1"/><testcase classname="TestThing" '
                             'name="combined[1-2]"><failure message="private-message">private-text</failure>'
                             '<system-out><![CDATA[private-logs]]></system-out><system-err>private-stderr'
                             '</system-err></testcase></testsuite></testsuites>')
        self.candidate.write_bytes(self.base.read_bytes())
        text = self.cli("compare", self.base, self.candidate, "--details", status=1)
        self.assertIn("combined", text)
        self.assertNotIn("private-", text)

    def test_surefire_namespace_and_retry_markers(self):
        attrs = ('xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
                 'xsi:noNamespaceSchemaLocation="https://example.invalid/schema.xsd" '
                 'version="3.0.2" tests="1" skipped="0" errors="0" failures="0"')
        for marker in ("flakyFailure", "flakyError"):
            body = f'<{marker} type="Throwable"><stackTrace>private-log</stackTrace><system-out/></{marker}>'
            self.candidate.write_text(suite(case(result=body), attrs))
            self.assertEqual(j.compare(self.base, self.candidate)[0], "INCOMPLETE")
        self.candidate.write_text(suite(case(result="<failure/><rerunFailure/>"), 'failures="1"'))
        self.assertEqual(j.compare(self.base, self.candidate)[0], "INCOMPLETE")

    def test_duplicates_even_with_different_source_files(self):
        self.invalid(suite(case() + case()))
        self.invalid('<testsuites>' + suite(case()) + suite(case()) + '</testsuites>')
        self.invalid(suite('<testcase file="a" name="same"/><testcase file="b" name="same"/>'))

    def test_bad_counts_never_replace_missing_results(self):
        for bad in ('tests="2"', 'tests="-1"', 'tests="1.0"', 'tests="1e3"', 'tests=" "',
                    'failures="1"', 'errors="1"', 'skipped="1"', 'disabled="1"', 'passed="0"',
                    'assertions="invalid"', 'tests="999999999999999"'):
            self.invalid(suite(case(), bad))
        self.invalid('<testsuites tests="0">' + suite(case()) + '</testsuites>')

    def test_unknown_status_and_conflicting_outcomes(self):
        for data in (case(result="<unknown/>"), case(result="<failure/><skipped/>"),
                     case(result="<failure/><failure/>"), '<testcase name="private-name" failure="oops"/>',
                     '<testcase name="x" status="failed"/>', '<testcase name="bad" flaky="true"/>',
                     '<testcase/>', '<testcase name="    "/>', '<testcase name="x">failed</testcase>',
                     '<system-out>' + case() + '</system-out>'):
            self.invalid(suite(data))

    def test_xml_safety(self):
        for raw in ('<!DOCTYPE testsuite>' + suite(case()),
                    '<!DOCTYPE testsuite [<!ENTITY msg "private-secret">]>' + suite(case("&msg;")),
                    '<!DOCTYPE testsuite SYSTEM "file:///private-path">' + suite(case()),
                    '<?xml-stylesheet href="file:///private-path"?>' + suite(case()),
                    '<?xml version="1.0" encoding="ISO-8859-1"?>' + suite(case()),
                    suite(case()).encode("utf-16"), b"\xff\xfe0", "<private-unfinished>", ""):
            self.invalid(raw)

    def test_size_depth_and_count_limits(self):
        self.invalid(b"x" * (j.MAX_BYTES+1))
        self.invalid(suite(case("x" * 513)))
        self.invalid('<testsuite name="deep">'*17 + case() + '</testsuite>'*17)
        self.invalid(suite("".join(f'<testcase name="{i}"/>' for i in range(j.MAX_CASES+1))))

    def test_links_and_inaccessible_files(self):
        for path in (self.candidate, self.root):
            self.cli("compare", self.base, path, status=2)
        self.candidate.symlink_to(self.base)
        self.cli("compare", self.base, self.candidate, status=2)

    def test_reused_destination_cannot_prove_preservation(self):
        self.base.write_text(suite(case("one") + case("two")))
        self.base.write_text(suite(case("one")))  # A focused rerun overwrites the baseline.
        self.candidate.hardlink_to(self.base)
        for path in (self.base, self.candidate):
            text = self.cli("compare", self.base, path, "--details", status=2)
            self.assertIn("Save the baseline separately", text)
            self.assertNotIn("secret-baseline-file", text)
            self.assertNotIn("PRESERVED", text)

    def test_independent_files_can_contain_identical_passes(self):
        self.candidate.write_bytes(self.base.read_bytes())
        self.assertIn("PRESERVED", self.cli("compare", self.base, self.candidate))

    def test_default_privacy_private_names_and_no_commands(self):
        marker = case('private-&lt;name&gt;-é', '<system-out>private-log</system-out>')
        self.base.write_text(suite(marker))
        self.candidate.write_bytes(self.base.read_bytes())
        with patch("subprocess.run", side_effect=AssertionError("No subprocesses")), \
                patch("os.system", side_effect=AssertionError("No commands")):
            self.assertNotIn("private-", self.cli("compare", self.base, self.candidate))
            text = self.cli("compare", self.base, self.candidate, "--details")
        self.assertIn(r"private-\u003cname\u003e-\u00e9", text)
        self.assertNotIn("private-log", text)
        self.assertNotIn("secret-baseline-file", text)

    def test_argument_error_keeps_paths_private(self):
        output = io.StringIO()
        with self.assertRaises(SystemExit) as stop, redirect_stderr(output):
            j.main(["compare", str(self.base), str(self.candidate), "--private-path"])
        self.assertEqual(stop.exception.code, 2)
        self.assertNotIn("private-path", output.getvalue())
        self.assertNotIn("secret-baseline-file", output.getvalue())

    def test_details_are_bounded(self):
        self.base.write_text(suite("".join(case(str(i)) for i in range(j.DETAIL_LIMIT + 1))))
        self.candidate.write_bytes(self.base.read_bytes())
        text = self.cli("compare", self.base, self.candidate, "--details")
        self.assertEqual(text.count("private-class"), j.DETAIL_LIMIT)
        self.assertIn("additional identities omitted 1", text)


if __name__ == "__main__":
    unittest.main()
