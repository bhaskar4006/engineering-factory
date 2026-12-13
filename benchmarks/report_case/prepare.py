"""Export a historical test-contract change to a fresh local folder. No Docker or network calls."""
import argparse
import ast
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BEFORE = "b6798d6320baedfbbec2ef5598c3b8f58b847d58"
AFTER = "f114a5440e9e734c6c0dce013f4e33592f079b9d"


def blob(rev, name):
    return subprocess.check_output(
        ["git", "--no-lazy-fetch", "--no-replace-objects", "-C", str(ROOT), "cat-file", "blob", rev + ":" + name],
        env=dict(os.environ, GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0"),
        stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)


def cases(source):
    """Read test names without importing historical code."""
    return sorted("test_junit." + group.name + "." + case.name
                  for group in ast.parse(source).body if isinstance(group, ast.ClassDef)
                  for case in group.body if isinstance(case, ast.FunctionDef) and case.name.startswith("test_"))


def prepare(out):
    files = ["junit.py", "test_junit.py", *["examples/junit/" + name + ".xml"
                                            for name in ("base", "fixed", "missing", "regression")]]
    original = {name: blob(BEFORE, name) for name in files}
    changed = {name: blob(AFTER, name) for name in files[:2]}
    legacy = cases(original["test_junit.py"])
    final = cases(changed["test_junit.py"])
    if len(set(legacy)) != 20 or len(final) != 22 or not set(legacy) <= set(final):
        raise ValueError("Expected all 20 old case names in the 22-case repair.")
    # Keep the same twenty regression cases throughout. The new contract has a separate check.
    policy = json.loads(blob(BEFORE, "pilot.json"))
    policy.update(repo="example/report-check", files=["src/" + name for name in files], cwd="src",
                  editable=["src/junit.py"], holdout="guard.py",
                  regression=["python", "-B", "-m", "unittest", "-q", *legacy],
                  regression_pattern="Ran 20 tests in ", failure="FAIL: one file was used twice",
                  success="PASS: independent reports and reused destinations distinguished")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    for folder, records in [("original", original), ("separate", original | {"test_junit.py": changed["test_junit.py"]}),
                            ("proposal", {"junit.py": changed["junit.py"]})]:
        for name, source in records.items():
            path = out / folder / "src" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source)
    (out / "policy.json").write_text(json.dumps(policy, indent=2) + "\n", encoding="utf8")
    (out / "guard.py").write_bytes(Path(__file__).with_name("guard.py").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="New folder for this exercise")
    args = parser.parse_args()
    try:
        prepare(args.out)
    except FileExistsError:
        parser.exit(1, "Choose a new folder. Existing files were left alone.\n")
    except (subprocess.SubprocessError, ValueError, OSError):
        parser.exit(1, "Use a trusted full Git clone containing both revisions and a new writable path.\n")
    print("Prepared a local example. Review the policy and fixture differences before running Docker.")
