"""Search for a faster assignment of independent CI checks. No CI changes."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import uuid

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import factory

SAMPLES = Path(__file__).resolve().parents[1] / "examples" / "research"
IMAGE = "python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
RULES = ("cyclic", "in-order", "snake", "longest-first", "refine")
MAX_EXTRA = 2
MIN_CASES = 8
MAX_CASES = 40
MAX_TESTS = 96
MAX_SOURCE = 8_192
WORST_LIMIT = 10


def check(condition, message):
    if not condition:
        raise ValueError(message)


def small_file(path, limit):
    with Path(path).open("rb") as stream:
        data = stream.read(limit + 1)
    check(len(data) <= limit, "input exceeds byte limit")
    return data.decode("utf-8")


def parse(data):
    def unique(entries):
        result = dict(entries)
        check(len(result) == len(entries), "duplicate JSON key")
        return result
    return json.loads(data, object_pairs_hook=unique)


def valid_plan(assignment, n, workers):
    # Index i identifies a single check. Each position has exactly one integer worker.
    return (type(assignment) is list and len(assignment) == n
            and all(type(i) is int and 0 <= i < workers for i in assignment)
            and len(set(assignment)) == workers)


def durations(times):
    return (type(times) is list and 2 <= len(times) <= MAX_TESTS
            and all(type(t) is int and 0 < t <= 86_400_000 for t in times))


def forecast(case):
    check(type(case) is dict and durations(case.get("estimate_ms")), "invalid forecast")
    workers = case.get("workers")
    check(type(workers) is int and 2 <= workers <= min(16, len(case["estimate_ms"])),
          "workers must be between 2 and 16 and fit the job count")
    return {"workers": workers, "estimate_ms": case["estimate_ms"]}


def load_cases(path):
    cases = parse(small_file(path, 256 * 1024))
    check(type(cases) is list and MIN_CASES <= len(cases) <= MAX_CASES,
          f"use {MIN_CASES}–{MAX_CASES} historical builds per window")
    for case in cases:
        known = forecast(case)
        check(set(case) == {*known, "actual_ms", "baseline"}, "unexpected case fields")
        n = len(case["estimate_ms"])
        check(durations(case["actual_ms"]) and len(case["actual_ms"]) == n, "invalid observations")
        check(valid_plan(case["baseline"], n, case["workers"]), "invalid baseline assignment")
    check(len(identities(cases)) == len(cases), "duplicate build in a window")
    return cases


def identities(cases):
    # Changing a baseline assignment does not make an old build a new observation.
    return {factory.digest([c["estimate_ms"], c["actual_ms"]]) for c in cases}


def allocate(rule, estimate_ms, workers):
    """Trusted local heuristics. No test outcomes enter the search function."""
    check(rule in RULES, "unknown built-in policy")
    indices = list(range(len(estimate_ms)))
    if rule == "cyclic":
        return [i % workers for i in indices]
    if rule != "in-order":
        indices.sort(key=estimate_ms.__getitem__, reverse=True)
    groups = [0] * len(indices)
    load = [0] * workers
    for rank, i in enumerate(indices):
        if rule == "snake":
            row, slot = divmod(rank, workers)
            target = workers - 1 - slot if row % 2 else slot
        else:
            target = min(range(workers), key=load.__getitem__)
        groups[i] = target
        load[target] += estimate_ms[i]
    if rule == "refine":
        # Each pass tries the best pair exchange from the longest shard.
        for _ in range(4):
            high = max(range(workers), key=load.__getitem__)
            best, move = max(load), None
            for i, x in enumerate(groups):
                if x != high:
                    continue
                for j, y in enumerate(groups):
                    if x == y:
                        continue
                    trial = load.copy()
                    change = estimate_ms[i] - estimate_ms[j]
                    trial[x] -= change
                    trial[y] += change
                    if max(trial) < best:
                        best, move = max(trial), (i, j, trial)
            if not move:
                break
            i, j, load = move
            groups[i], groups[j] = groups[j], groups[i]
    return groups


def elapsed(case, groups):
    loads = [0] * case["workers"]
    for worker, ms in zip(groups, case["actual_ms"], strict=True):
        loads[worker] += ms
    return max(loads)


def score(cases, plans):
    check(type(plans) is list and len(plans) == len(cases), "candidate skipped builds")
    before, after = [], []
    for case, plan in zip(cases, plans, strict=True):
        check(valid_plan(plan, len(case["actual_ms"]), case["workers"]), "invalid assignment")
        before.append(elapsed(case, case["baseline"]))
        after.append(elapsed(case, plan))
    gains = [100 * (a - b) / a for a, b in zip(before, after)]
    i90 = math.ceil(len(cases) * .9) - 1
    return {
        "builds": len(cases), "wins": sum(g > 0 for g in gains),
        "total_ms": [sum(before), sum(after)],
        "p90_ms": [sorted(before)[i90], sorted(after)[i90]],
        "median_gain_pct": median(gains), "worst_gain_pct": min(gains),
    }


def failures(result, target):
    reasons = []
    if result["worst_gain_pct"] < -WORST_LIMIT:
        reasons.append("a build slowed by more than 10%")
    if result["p90_ms"][1] > result["p90_ms"][0]:
        reasons.append("p90 increased")
    if result["total_ms"][1] >= result["total_ms"][0]:
        reasons.append("no net time saved")
    if result["median_gain_pct"] < target:
        reasons.append("median gain below target")
    return reasons


# Only the Docker runner imports an external proposal. The scoring code stays outside.
DRIVER = """import json, resource
resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
from candidate import assign
with open('inputs.json', encoding='utf-8') as f:
    inputs = json.load(f)
print(json.dumps([assign(x['estimate_ms'], x['workers']) for x in inputs], allow_nan=False))
"""


def isolated(source, inputs):
    check(type(source) is str and 0 < len(source.encode()) <= MAX_SOURCE, "invalid proposal size")
    config = {"cwd": "bench", "image": IMAGE, "regression": ["python", "-B", "-S", "driver.py"]}
    files = {"bench/driver.py": DRIVER, "bench/candidate.py": source,
             "bench/inputs.json": json.dumps(inputs)}
    code, output = factory.run_check(config, files, "regression", host=False)
    check(code == 0, "proposal failed in Docker")
    return json.loads(output)


def evaluate(cases, name, source=None):
    inputs = [forecast(c) for c in cases]
    if source is None:
        plans = [allocate(name, **job) for job in inputs]
    else:
        plans = isolated(source, inputs)
    result = score(cases, plans)
    if source is not None:
        # Re-run in a fresh environment, with row order reversed as a consistency probe.
        replay = isolated(source, list(reversed(inputs)))
        check(type(replay) is list and factory.digest(replay[::-1]) == factory.digest(plans),
              "inconsistent allocation")
    return result, plans


def propose(model, scores):
    # No source code, durations, repo metadata or holdout data in this request.
    result = factory.model(
        model,
        "Write a deterministic, pure Python function assign(estimate_ms, workers) returning a "
        "list of integer worker ids for each estimated test duration in order, using all workers "
        "0 through workers-1. Minimize maximum total assigned duration. Use a different heuristic "
        "from the ones listed. 2 to 96 positive integers and 2 to 16 workers, at least one test "
        "per worker. No I/O, external packages, subprocesses, markdown, or hidden state. "
        "Limit source to 8192 bytes and execution to 3 CPU seconds for 40 cases.",
        scores, {"source": {"type": "string"}})
    return result["source"]


def summary(rows):
    return [{"name": row["name"], "median_gain_pct": round(row["train"]["median_gain_pct"], 2),
             "passes": not row["failed"]} for row in rows]


def search(train_path, holdout_path, target=10, candidates=(), generate=0, model="gpt-5-mini"):
    check(type(target) is int and 1 <= target <= 90, "target must be 1–90 percent")
    check(type(generate) is int and 0 <= generate <= MAX_EXTRA - len(candidates),
          "at most two extra proposals, including model calls")
    check(factory.valid_model(model) and (model.startswith("claude-code:") or
          re.fullmatch(r"[a-zA-Z0-9._-]{1,64}", model)), "invalid model name")
    train = load_cases(train_path)
    if generate:
        image = subprocess.run(["docker", "image", "inspect", IMAGE],
                               capture_output=True, timeout=10)
        check(image.returncode == 0, "verify pinned local Docker image before paid requests")
    rows, sources = [], {}

    def try_policy(name, source=None):
        result, _ = evaluate(train, name, source)
        rows.append({"name": name, "train": result, "failed": failures(result, target)})
        if source is not None:
            sources[name] = {"source": source, "sha256": sha256(source.encode()).hexdigest()}

    for rule in RULES:
        try_policy(rule)
    for i, candidate in enumerate(candidates, 1):
        try_policy(f"local-{i}", small_file(candidate, MAX_SOURCE))
    for i in range(generate):
        source = propose(model, {"target_pct": target, "prior": summary(rows)})
        check(type(source) is str, "model did not supply source")
        try_policy(f"generated-{i + 1}", source)

    report = {
        "experiment": "independent-check-assignment-v1", "target_pct": target,
        "train_sha256": factory.digest(train), "trials": rows,
        "model": model if generate else None, "model_calls": generate,
        "docker_image": IMAGE if sources else None, "proposals": sources,
        "selected": None, "decision": "KEEP", "reasons": ["no training candidate passed"],
    }
    passing = [row for row in rows if not row["failed"]]
    if not passing:
        return report
    # Only the training winner sees the final evaluation. Never try a runner-up.
    winner = max(passing, key=lambda row: (row["train"]["median_gain_pct"],
                                         -row["train"]["total_ms"][1]))["name"]
    report["selected"] = winner
    validation = load_cases(holdout_path)
    check(identities(train).isdisjoint(identities(validation)), "holdout overlaps training builds")
    result, plans = evaluate(validation, winner, sources.get(winner, {}).get("source"))
    rejected = failures(result, target)
    report.update(holdout_sha256=factory.digest(validation), holdout=result, assignments=plans,
                  reasons=rejected, decision="DISCUSS" if not rejected else "KEEP")
    return report


def evidence_path():
    root = Path("reports")
    check(not root.is_symlink(), "refusing symlink report folder")
    root.mkdir(mode=0o700, exist_ok=True)
    return root / ("research-" + uuid.uuid4().hex + ".json")


def exclusive(path):
    return os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb")


@contextmanager
def usage_log(report_path, enabled):
    if not enabled:
        yield
        return
    path = report_path.with_suffix(".usage.jsonl")
    with exclusive(path) as stream:
        print("Local model usage", path)
        token = factory.USAGE.set(stream)
        try:
            yield
        finally:
            factory.USAGE.reset(token)


def display(report, path):
    if report["demo"]:
        print("Synthetic CI example • offline comparison")
    print("Training policy      Median gain    Worst gain     Gates")
    for row in report["trials"]:
        result = row["train"]
        print(f"{row['name']:18} {result['median_gain_pct']:10.1f}%"
              f" {result['worst_gain_pct']:12.1f}%     {', '.join(row['failed']) or 'pass'}")
    if report["selected"]:
        trial = report["holdout"]
        before, after = trial["total_ms"]
        print(f"Locked {report['selected']} • held-out median gain {trial['median_gain_pct']:.1f}%"
              f" • {trial['wins']}/{trial['builds']} wins • {before} → {after} ms total")
    print(report["decision"], ", ".join(report["reasons"]) or "Verify on a fresh CI run.")
    print("Local evidence", path)
    print("Modeled elapsed time only. No CI changes made.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("demo", help="run the bundled offline benchmark")
    tune = commands.add_parser("tune", help="compare assignments on two historical windows")
    tune.add_argument("train", type=Path)
    tune.add_argument("holdout", type=Path)
    tune.add_argument("--target", type=int, default=10, help="required median reduction in percent")
    tune.add_argument("--candidate", type=Path, action="append", default=[],
                      help="evaluate a local source file only inside Docker")
    tune.add_argument("--generate", type=int, default=0, choices=(0, 1, 2),
                      help="opt into this many paid model invocations, requires Docker")
    tune.add_argument("--model", default="gpt-5-mini")
    plan = commands.add_parser("plan", help="preview a built-in policy on future estimates")
    plan.add_argument("policy", choices=RULES)
    plan.add_argument("input", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.mode == "plan":
            case = parse(small_file(args.input, 4096))
            job = forecast(case)
            check(job == case, "supply estimates and workers only")
            print(json.dumps({"policy": args.policy, "assignment": allocate(args.policy, **job)}))
            return
        path = evidence_path()
        with usage_log(path, args.mode == "tune" and args.generate):
            if args.mode == "demo":
                report = search(SAMPLES / "train.json", SAMPLES / "holdout.json")
            else:
                report = search(args.train, args.holdout, args.target, args.candidate,
                                args.generate, args.model)
        report["demo"] = args.mode == "demo"
        with exclusive(path) as out:
            out.write(factory.encode(report) + b"\n")
        display(report, path)
    except (ValueError, OSError, RecursionError, factory.Stop, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
