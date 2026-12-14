"""Exercise only the bundled TypeScript client against three synthetic Go responses. Node 24+."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.parsers.expat import ExpatError

HERE = Path(__file__).resolve().parent
if not __package__:
    sys.path.insert(0, str(HERE.parents[1]))

from tools import junit

CONTRACT = HERE.parent / "spec" / "welcome-behavior.json"
CASES = ("default language", "Spanish requested", "unsupported language")
FAILURE = {"baseline": CASES[1], "regression": CASES[2], "candidate": None}


def verify_report(mode, code, data):
    failed = FAILURE[mode]
    expected = {((), "test", name): "failed" if name == failed else "passed" for name in CASES}
    try:
        actual = junit.outcomes(data)
    except (ValueError, ExpatError):
        raise ValueError("Expected named cases from the Node JUnit reporter.") from None
    if code != int(failed is not None) or actual != expected:
        raise ValueError(f"Unexpected {mode} test output. Check Node 24 and the three example files.")


def capture(node, responses):
    if responses.is_symlink() or not responses.is_file() or responses.stat().st_size > 16_384:
        raise ValueError("Use the small local output of the example Go program")
    raw = responses.read_bytes()
    if raw != (HERE / "responses.json").read_bytes():
        raise ValueError("The responses differ from the synthetic snapshot. Inspect the provider first.")
    with tempfile.TemporaryDirectory(prefix="welcome-example-") as d:
        folder = Path(d)
        shutil.copyfile(HERE / "client.test.mts", folder / "client.test.mts")
        shutil.copyfile(CONTRACT, folder / "welcome-behavior.json")
        (folder / "responses.json").write_bytes(raw)
        reports = {}
        for mode in FAILURE:
            # One process per revision with only the trusted example loaded. Ask
            # Node for named assertions rather than a single test-file wrapper.
            run = subprocess.run([node, "--test", "--test-isolation=none", "--test-reporter=junit",
                                  "client.test.mts"], cwd=folder, stdin=subprocess.DEVNULL,
                                 capture_output=True, timeout=30, env={"HOME": d, "WELCOME_MODE": mode})
            verify_report(mode, run.returncode, run.stdout)
            reports[mode] = run.stdout
        return reports


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New private directory for three XML files")
    parser.add_argument("--responses", type=Path, default=HERE / "responses.json",
                        help="Optional fresh output of the bundled Go example, compared byte-for-byte")
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.is_symlink():
        raise ValueError("Choose a new output directory")
    node = shutil.which("node")
    if node is None:
        raise ValueError("This optional exercise needs Node 24 or later")
    reports = capture(str(Path(node).resolve()), args.responses)
    args.out.mkdir(mode=0o700, parents=True)
    for revision, data in reports.items():
        path = args.out / (revision + ".xml")
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as file:
            file.write(data)
    print("Synthetic Go responses and real TypeScript assertions. Two deliberate failures reproduced.")
    print("Compare baseline.xml with regression.xml and candidate.xml in", args.out)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit("Example stopped. " + ascii(str(error)))
