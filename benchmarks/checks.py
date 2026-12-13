"""Repeat four matched Docker exercises. Local measurements only. No approval operations."""
import argparse
import csv
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import factory as f  # noqa: E402

SCENARIOS = ("valid", "with-design", "regression", "already-fixed")
FIELDS = ("pair", "scenario", "first_jobs", "verdict", "jobs_1_ms", "jobs_2_ms")
SEED = 940721


def order(blocks):
    """One of each scenario in every block, counterbalance order within each scenario."""
    rng = random.Random(SEED)
    for rep in range(blocks):
        cases = list(SCENARIOS)
        rng.shuffle(cases)
        for name in cases:
            first = (rep + SCENARIOS.index(name)) % 2 + 1
            yield name, (first, 3 - first)


def run_case(name, workers, dest):
    baseline = ROOT
    source = f.FIX
    if name == "regression":
        source = f.FIX.replace("{name}", "{name.strip()}")
    if name == "already-fixed":
        baseline = dest / "already"
        for path in f.read(ROOT / "pilot.json")["files"]:
            target = baseline / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(f.FIX.encode() if path == f.SAMPLE else (ROOT / path).read_bytes())
        source = f.FIX.replace("not name.strip()", "not name or name.isspace()")
    candidate = dest / "candidate" / f.SAMPLE
    candidate.parent.mkdir(parents=True)
    candidate.write_text(source, encoding="utf8")
    out = dest / "verification"
    args = [sys.executable, "-B", "-E", "-s", str(ROOT / "factory.py"), "check", str(baseline),
            str(dest / "candidate"), "--out", str(out), "--jobs", str(workers)]
    if name == "with-design":
        args.extend(["--design", str(ROOT / "examples/design.json")])
    start = time.monotonic_ns()
    completed = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True, cwd=ROOT)
    elapsed = round((time.monotonic_ns() - start) / 1e6)
    if name in ("valid", "with-design"):
        f.require(completed.returncode == 0, "A good change failed. Check the pinned Docker image and runner.")
        result = f.read(out / "evidence.json")
        checks = [(x["state"], x["check"], x["exit"]) for x in result["checks"]]
        f.require(result["runner"] == "docker" and result["mode"] == "local" and checks ==
                  [("base", "regression", 0), ("base", "acceptance", 1),
                   ("candidate", "regression", 0), ("candidate", "acceptance", 0)],
                  "Unexpected verification result")
        f.require(("design" in result) == (name == "with-design"), "Wrong design receipt")
        if name == "with-design":
            f.require(result["design"]["baseline_passed"] == [0, 3]
                      and result["design"]["candidate_passed"] == [0, 1, 2, 3], "Wrong case coverage")
        return elapsed, "verified", [checks, result.get("design"), result["baseline"],
                                     result["diff_sha256"], result["policy"]]
    reason = ("candidate acceptance failed", "FAIL: changed nonblank input") if name == "regression" else (
        "base acceptance failed", "PASS: guest fallback and nonblank names")
    f.require(completed.returncode != 0 and all(t in completed.stderr for t in reason)
              and not out.exists(), "The intended rejection was missing. Check the failure reason.")
    return elapsed, "rejected", reason


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blocks", type=int, default=1, help="1–10 blocks of four pairs. 32 container runs per block.")
    parser.add_argument("--out", type=Path, required=True, help="New local CSV path")
    args = parser.parse_args(argv)
    f.require(1 <= args.blocks <= 10, "Choose one to ten blocks")
    f.require(args.out.suffix == ".csv", "Use a fresh .csv file")
    with args.out.open("x", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for i, (case, jobs) in enumerate(order(args.blocks), 1):
            row = dict(pair=i, scenario=case, first_jobs=jobs[0])
            results = []
            for workers in jobs:
                with tempfile.TemporaryDirectory(prefix="factory-check-fixture-") as scratch:
                    elapsed, verdict, contract = run_case(case, workers, Path(scratch))
                results.append((verdict, contract))
                row["jobs_" + str(workers) + "_ms"] = elapsed
            f.require(results[0] == results[1], "The two schedules disagreed")
            row["verdict"] = verdict
            writer.writerow(row)
            stream.flush()
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    try:
        main()
    except (f.Stop, OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit("Measurement stopped. " + str(error))
