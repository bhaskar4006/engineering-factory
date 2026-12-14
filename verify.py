"""One local release check. Extra validators run only when explicitly requested."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import factory

ROOT = Path(__file__).resolve().parent


def clean_env(home):
    return dict(HOME=str(home), PATH=os.environ.get("PATH", os.defpath), LANG="C.UTF-8",
                GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
                GIT_ALLOW_PROTOCOL="", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
                DISABLE_AUTOUPDATER="1")


def run(command, env, timeout):
    result = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, env=env, timeout=timeout,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError("Command failed. Last output " + ascii(result.stdout[-1200:]))
    return result.stdout


def worker(index):
    with TemporaryDirectory() as home:
        env = clean_env(home)
        env["TMPDIR"] = home
        output = run([sys.executable, "-I", "-B", str(ROOT / "tests" / "suite_worker.py"), str(index)], env, 240)
        # The normal unittest diagnostics precede a final machine-readable line on success.
        return json.loads(output.rstrip().rpartition("\n")[2])


def tests(jobs=1):
    if not shutil.which("git"):
        raise ValueError("Install Git to test the disposable worktree fixtures")
    if jobs == 2:
        from tests.suite_worker import confirm
        with ThreadPoolExecutor(max_workers=2) as pool:
            reports = list(pool.map(worker, (0, 1)))
        return f"{confirm(reports)} tests on two workers, all discovered test IDs accounted for"
    with TemporaryDirectory() as home:
        output = run([sys.executable, "-I", "-B", "-m", "unittest", "discover",
                      "-s", str(ROOT / "tests"), "-t", str(ROOT), "-q"],
                     clean_env(home), 240)
    count = re.search(r"^Ran ([1-9][0-9]*) tests? in ", output, re.M)
    if not count or not output.strip().endswith("OK"):
        raise ValueError("Check for skipped or missing tests with python3 -m unittest discover -v")
    return f"{count[1]} tests including fixture builds, reviews, research, worktrees and delivery"


def skills():
    binary = shutil.which("claude")
    if not binary or not Path(binary).is_absolute():
        raise ValueError("Install a trusted Claude Code CLI on an absolute PATH entry")
    with TemporaryDirectory() as home:
        env = clean_env(home)
        version = run([binary, "--version"], env, 25).strip()
        for part in ("skills", "agents"):
            run([binary, "plugin", "validate", ".claude/" + part, "--strict"], env, 45)
    return f"{version} validated both project component directories"


def docker():
    cfg = factory.policy(ROOT / "pilot.json")
    files = {name: (ROOT / name).read_text(encoding="utf8") for name in cfg["files"]}
    snap = {"files": files}
    checks = factory.verify(cfg, snap, {factory.SAMPLE: factory.FIX})
    if [r["exit"] for r in checks] != [0, 1, 0, 0]:
        raise ValueError("Unexpected positive-control results")
    # A plausible fix also trims valid names. Require the specific failure.
    wrong = factory.FIX.replace("{name}", "{name.strip()}")
    try:
        factory.verify(cfg, snap, {factory.SAMPLE: wrong})
    except factory.Stop as exc:
        if "candidate acceptance failed" in str(exc) and "FAIL: changed nonblank input" in str(exc):
            return "Pinned image accepted the valid patch and rejected trimming a nonblank name"
        raise
    raise ValueError("A wrong patch passed the independent check")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=1,
                        help="Offline test processes (default 1). Optional validators stay sequential.")
    parser.add_argument("--claude", action="store_true", help="Validate project metadata with Claude Code")
    parser.add_argument("--docker", action="store_true", help="Exercise positive and negative controls in Docker")
    parser.add_argument("--json", action="store_true", help="Write a compact JSON result to stdout")
    args = parser.parse_args(argv)
    results = []
    for name, selected, check in (("suite", True, lambda: tests(args.jobs)), ("claude", args.claude, skills),
                                  ("docker", args.docker, docker)):
        started = time.monotonic()
        status, detail = "SKIPPED", "Optional. Request with --" + name
        if selected:
            try:
                detail = check()
                status = "PASS"
            except (OSError, KeyError, ValueError, factory.Stop, subprocess.SubprocessError) as exc:
                status, detail = "FAIL", str(exc)
        results.append(dict(check=name, status=status, detail=detail, seconds=round(time.monotonic()-started, 2)))
        if not args.json:
            print(f"{status:7} {name:7} {detail}", flush=True)
    if args.json:
        print(json.dumps(dict(python=sys.version.split()[0], checks=results), indent=2))
    return int(any(r["status"] == "FAIL" for r in results))


if __name__ == "__main__":
    sys.exit(main())
