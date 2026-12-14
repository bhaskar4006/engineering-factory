"""Compare two local JUnit XML reports. Never runs tests, changes files or authorizes a release."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import stat
import sys
from xml.etree.ElementTree import TreeBuilder
from xml.parsers import expat

EXAMPLES = Path(__file__).resolve().parents[1] / "examples/junit"
MAX_BYTES = 2 * 1024 * 1024
MAX_CASES = 10_000
DETAIL_LIMIT = 100
EXIT = {"IMPROVED": 0, "PRESERVED": 0, "REGRESSION": 1, "UNRESOLVED": 1, "INCOMPLETE": 3}
RESULT = {"failure": "failed", "error": "error", "skipped": "skipped"}
RETRY = {"flakyFailure", "flakyError", "rerunFailure", "rerunError"}
LOG = {"system-out", "system-err"}
META = LOG | {"properties"}
CHILDREN = {
    None: {"testsuites", "testsuite"},
    "testsuites": {"testsuite", "testcase"},
    "testsuite": {"testsuite", "testcase"} | META,
    "testcase": set(RESULT) | RETRY | META,
    "properties": {"property"},
    **{kind: LOG | {"stackTrace"} for kind in RETRY},
}
TEXT = LOG | set(RESULT) | RETRY | {"stackTrace", "property"}
TOTALS = {"tests", "failures", "errors", "skipped", "disabled", "passed"}
SUITE_ATTRS = TOTALS | set(("name time timestamp hostname id package assertions version "
                           "xmlns:xsi xsi:noNamespaceSchemaLocation").split())
CASE_ATTRS = set("name classname time assertions file line failure".split())


class Invalid(ValueError):
    """Only print fixed diagnostics. Report fields and parser errors may be sensitive."""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse ordinarily repeats the unrecognized input, which can include a private path.
        self.exit(2, "INVALID • Check the command with python3 tools/junit.py --help.\n")


def require(ok, message):
    if not ok:
        raise Invalid(message)


def count(value):
    require(re.fullmatch("[0-9]{1,9}", value), "Expected a bounded nonnegative integer count.")
    return int(value)


def parse(raw):
    """Feed only tags and attributes to the tree. Reject XML extensions before processing them."""
    require(len(raw) <= MAX_BYTES, "Report exceeds 2 MiB.")
    text = raw.decode("utf-8-sig")
    require("\x00" not in text, "Use UTF-8 XML.")
    parser = expat.ParserCreate("UTF-8")
    tree, stack, summary = TreeBuilder(), [], {}
    elements = 0

    def deny(*_):
        raise Invalid("Unsupported XML declaration, instruction or entity.")

    def declaration(version, encoding, standalone):
        if version != "1.0" or encoding and encoding.lower() not in ("utf-8", "utf8"):
            deny()

    def start(tag, attrs):
        nonlocal elements
        elements += 1
        require(elements <= 50_000 and len(stack) < 16 and len(attrs) <= 40, "XML structure exceeds limits.")
        parent = stack[-1] if stack else None
        require(tag in CHILDREN.get(parent, ()), "Unsupported report structure or result marker.")
        if tag in ("testsuites", "testsuite", "testcase"):
            allowed = CASE_ATTRS if tag == "testcase" else SUITE_ATTRS
            require(set(attrs) <= allowed, "Unsupported suite or case attributes.")
            if "assertions" in attrs:
                count(attrs["assertions"])
            # Keep only identifiers, outcome flags and totals in the tree.
            keys = {"name", "classname"} | TOTALS
            clean = {key: value for key, value in attrs.items() if key in keys}
            if "failure" in attrs:
                clean["failure"] = "present"
        else:
            clean = {"todo": "true"} if tag == "skipped" and attrs.get("type") == "todo" else {}
        tree.start(tag, clean)
        stack.append(tag)

    def end(tag):
        tree.end(tag)
        stack.pop()

    def data(value):
        require(not value.strip() or stack and stack[-1] in TEXT, "Unexpected text outside test output.")

    def comment(value):
        # Node reports aggregate counts in root comments. Some modes count invisible parent tests.
        if stack == ["testsuites"]:
            parts = value.strip().split(maxsplit=1)
            if parts and parts[0] in ("tests", "suites", "pass", "fail", "cancelled", "skipped", "todo"):
                require(len(parts) == 2 and parts[0] not in summary, "Ambiguous reporter summary.")
                summary[parts[0]] = count(parts[1])

    parser.XmlDeclHandler = declaration
    parser.StartDoctypeDeclHandler = parser.EntityDeclHandler = parser.ExternalEntityRefHandler = deny
    parser.ProcessingInstructionHandler = parser.SkippedEntityHandler = deny
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.CharacterDataHandler, parser.CommentHandler = data, comment
    parser.Parse(text, True)
    return tree.close(), summary


def identifier(value):
    require(value and value.strip() and value.isprintable() and len(value) <= 512,
            "Case and suite identities must be short, printable and nonempty.")
    return value


def _snapshot(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "Use a regular local file without links.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_BYTES, "Expected a report up to 2 MiB.")
        raw = stream.read(MAX_BYTES + 1)
    return outcomes(raw), info


def read(path):
    return _snapshot(path)[0]


def outcomes(raw):
    """Map individual test identities to outcomes without retaining logs or paths."""
    root, summary = parse(raw)
    cases = {}

    def visit(node, path):
        if node.tag == "testcase":
            name = identifier(node.get("name"))
            cls = identifier(node.get("classname")) if node.get("classname") else ""
            require(path or cls, "A direct test case needs a class name.")
            require(path or cls != "test" or not re.search(r"\.[cm]?[jt]sx?$", name, re.I),
                    "Possible file-only Node summary. Export individual tests.")
            key = (path, cls, name)
            require(key not in cases, "Duplicate test identity. Compare one unambiguous run per revision.")
            require(len(cases) < MAX_CASES, "Report exceeds 10,000 test cases.")
            outcomes = [child for child in node if child.tag in RESULT]
            retry = any(child.tag in RETRY for child in node)
            require(len(outcomes) <= 1 and ("failure" not in node.attrib or node.find("failure") is not None),
                    "Conflicting or incomplete case outcome.")
            marker = outcomes[0].tag if outcomes else None
            cases[key] = "flaky" if retry else RESULT.get(marker, "passed")
            return Counter(tests=1, failures=int(marker == "failure"), errors=int(marker == "error"),
                           skipped=int(marker == "skipped"), passed=int(not marker and not retry),
                           todo=int(bool(outcomes and outcomes[0].get("todo"))))
        if node.tag == "testsuite":
            path = (*path, identifier(node.get("name")))
        totals = Counter(suites=int(node.tag == "testsuite"))
        for child in node:
            if child.tag in ("testcase", "testsuite"):
                totals.update(visit(child, path))
        for field in TOTALS & set(node.attrib):
            require(count(node.get(field)) == totals[field], "Declared suite counts differ from test cases.")
        return totals

    totals = visit(root, ())
    expected = {"tests": totals["tests"], "suites": totals["suites"], "pass": totals["passed"],
                "fail": totals["failures"] + totals["errors"], "cancelled": 0,
                "skipped": totals["skipped"] - totals["todo"], "todo": totals["todo"]}
    require(all(value == expected[key] for key, value in summary.items()),
            "Reporter summary differs from the individual results. Check for hidden or cancelled tests.")
    return cases


def compare(base, candidate):
    before, base_info = _snapshot(base)
    after, candidate_info = _snapshot(candidate)
    require(not os.path.samestat(base_info, candidate_info),
            "Both inputs refer to one file. Save the baseline separately before rerunning the tests.")
    old, new = set(before), set(after)
    shared = old & new
    groups = {
        "preserved": {k for k in shared if before[k] == after[k] == "passed"},
        "newly_broken": {k for k in shared if before[k] == "passed" and after[k] in ("failed", "error")},
        "newly_skipped": {k for k in shared if before[k] != "skipped" and after[k] == "skipped"},
        "fixed": {k for k in shared if before[k] == "failed" and after[k] == "passed"},
        "new": new - old,
        "missing": old - new,
    }
    groups["unresolved"] = (shared - set().union(*groups.values())) | {
        k for k in new - old if after[k] != "passed"}
    earlier, current = Counter(before.values()), Counter(after.values())
    if groups["newly_broken"]:
        verdict = "REGRESSION"
    elif current["failed"]:
        verdict = "UNRESOLVED"
    elif (not old or not new or groups["missing"] or any(earlier[k] or current[k]
            for k in ("skipped", "error", "flaky"))):
        verdict = "INCOMPLETE"
    else:
        verdict = "IMPROVED" if groups["fixed"] else "PRESERVED"
    return verdict, groups, earlier, current


def display(result, details=False):
    verdict, groups, earlier, current = result
    print(verdict)
    for label, counts in (("Base", earlier), ("Candidate", current)):
        print(label, "•", counts.total(), "cases •", " • ".join(
            f"{counts[k]} {k if k != 'error' or counts[k] == 1 else 'errors'}"
            for k in ("passed", "failed", "error", "skipped", "flaky")))
    print(" • ".join(f"{len(keys)} {name.replace('_', ' ')}" for name, keys in groups.items()))
    if details:
        for group, keys in groups.items():
            for key in sorted(keys)[:DETAIL_LIMIT]:
                escaped = json.dumps(key, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e")
                print(group, escaped)
            if len(keys) > DETAIL_LIMIT:
                print(group, "additional identities omitted", len(keys) - DETAIL_LIMIT)
    print("Reported cases only. Verify the runner status and test selection independently.")
    return EXIT[verdict]


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="Three synthetic examples")
    cmd = sub.add_parser("compare", allow_abbrev=False, help="Compare individual test outcomes")
    cmd.add_argument("base", type=Path)
    cmd.add_argument("candidate", type=Path)
    cmd.add_argument("--details", action="store_true", help="Print private, escaped test identities")
    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            return display(compare(args.base, args.candidate), args.details)
        for label, file in (("Same score, different tests", "regression.xml"),
                            ("Green after dropping a test", "missing.xml"),
                            ("Fixed with earlier passes preserved", "fixed.xml")):
            print("SIMULATION •", label)
            display(compare(EXAMPLES / "base.xml", EXAMPLES / file))
        return 0
    except (ValueError, OSError, expat.ExpatError) as err:
        reason = str(err) if isinstance(err, Invalid) else "Check file access, UTF-8 encoding and XML syntax."
        print("INVALID •", reason, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
