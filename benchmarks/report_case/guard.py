"""A separate acceptance check for the test-report comparison utility."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import junit

def result(a, b):
    stream = StringIO()
    with redirect_stdout(stream), redirect_stderr(stream):
        status = junit.main(["compare", str(a), str(b)])
    return status, stream.getvalue().strip().split()[0]

def check(ok, message):
    if not ok:
        raise SystemExit("FAIL: " + message)

with TemporaryDirectory() as folder:
    paths = [Path(folder) / name for name in ("base.xml", "latest.xml", "same.xml")]
    original, current, alias = paths
    def xml(*names):
        return '<testsuite name="Account">' + ''.join(f'<testcase name="{name}"/>' for name in names) + '</testsuite>'
    original.write_text(xml("first", "retry", "cancel"))
    current.write_text(original.read_text())
    check(result(original, current) == (0, "PRESERVED"), "identical content in separate reports")
    current.write_text(xml("first", "retry"))
    check(result(original, current) == (3, "INCOMPLETE"), "a focused run lost a previous check")
    alias.hardlink_to(current)
    check(result(current, current) == (2, "INVALID"), "one file was used twice")
    check(result(current, alias) == (2, "INVALID"), "two names for the same report")
    print("PASS: independent reports and reused destinations distinguished")
