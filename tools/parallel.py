"""Preview a local batch or build approved issues concurrently. Never publish."""
import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import factory
from tools.file_scope import related_paths
from tools.release import slug, unique_fields

ROOT = Path(__file__).resolve().parents[1]
# factory.py build uses one generation and two independent review invocations.
CALLS_PER_BUILD = 3
MAX_WORKERS = 4


@dataclass(frozen=True)
class Job:
    id: str
    policy: Path
    issue: int
    approval: str | None
    config: dict
    demo: bool = False


def demo_jobs():
    policy = ROOT / "pilot.json"
    # Two isolated copies of the same trusted fixture, never live issue identities.
    return [Job(key, policy, 1, None, factory.policy(policy), True)
            for key in ("greet-blank", "greet-padding")]


def check_pair(first, second):
    if first.id == second.id:
        raise ValueError(f"duplicate task ID {first.id}")
    if first.config["repo"].casefold() != second.config["repo"].casefold():
        return
    if first.issue == second.issue:
        raise ValueError(f"{first.id} and {second.id} refer to the same issue")
    for writer, reader in ((first, second), (second, first)):
        edits = writer.config["editable"]
        inputs = set(map(str.casefold, reader.config["files"]))
        related = related_paths([*inputs, *edits])
        for path in edits:
            for match in related[path.casefold()]:
                if match in inputs:
                    raise ValueError(f"{writer.id} writes {path} overlapping {reader.id} input {match}. Split the batch.")


def load_manifest(path, live):
    source = path.resolve()
    data = json.loads(source.read_text(encoding="utf8"), object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or set(data) != {"workers", "request_limit", "tasks"}:
        raise ValueError("expected workers, request_limit and tasks")
    workers, limit, entries = data["workers"], data["request_limit"], data["tasks"]
    if type(workers) is not int or not 1 <= workers <= MAX_WORKERS:
        raise ValueError(f"workers must be 1 to {MAX_WORKERS}")
    if not isinstance(entries, list) or not entries:
        raise ValueError("tasks must be a nonempty list")
    if type(limit) is not int or limit < len(entries) * CALLS_PER_BUILD:
        raise ValueError(f"request_limit must cover {len(entries) * CALLS_PER_BUILD} model invocations")
    jobs = []
    for item in entries:
        if not isinstance(item, dict) or set(item) != {"id", "policy", "issue", "approval"}:
            raise ValueError("each task needs id, policy, issue and approval")
        key, issue, approval = slug(item["id"]), item["issue"], item["approval"]
        if type(issue) is not int or issue < 1:
            raise ValueError(f"{key} needs a positive issue number")
        if live or approval is not None:
            if not isinstance(approval, str) or not re.fullmatch(r"[0-9a-f]{64}", approval):
                raise ValueError(f"{key} needs the approved plan SHA-256")
        name = item["policy"]
        if not factory.safe(name) or not name.endswith(".json"):
            raise ValueError(f"{key} needs a relative policy JSON path")
        policy = (source.parent / name).resolve()
        if not policy.is_relative_to(source.parent):
            raise ValueError(f"{key} policy leaves the batch folder")
        job = Job(key, policy, issue, approval, factory.policy(policy))
        for other in jobs:
            check_pair(other, job)
        jobs.append(job)
    return jobs, workers, limit


def summary(jobs, workers, limit, mode):
    rows = []
    for job in jobs:
        cfg = job.config
        rows.append(dict(id=job.id, repo=cfg["repo"], issue=job.issue,
                         status="planned", editable=cfg["editable"], base=cfg["base"],
                         builder=cfg["builder"], reviewer=cfg["reviewer"],
                         policy_sha256=factory.digest(cfg), has_approval=job.approval is not None,
                         evidence=None, evidence_sha256=None, log=None, error=None))
    return dict(schema=1, mode=mode, workers=workers, request_limit=limit,
                request_ceiling=0 if mode == "demo" else CALLS_PER_BUILD * len(jobs),
                request_unit="factory_invocation", tasks=rows)


def validate_evidence(job, folder):
    path = folder / "evidence.json"
    evidence = factory.read(path)
    diff = (folder / "change.diff").read_bytes().decode("utf8")
    if (evidence["mode"] != ("demo" if job.demo else "live")
            or evidence["repo"] != job.config["repo"] or evidence["issue"] != job.issue
            or (not job.demo and evidence["snapshot"] != job.approval)
            or not diff or factory.digest(diff) != evidence["diff_sha256"]
            or not evidence["changes"] or not set(evidence["changes"]) <= set(job.config["editable"])):
        raise ValueError("candidate did not match the expected evidence")
    expected = [("base", "regression", 0), ("base", "acceptance", 1),
                ("candidate", "regression", 0), ("candidate", "acceptance", 0)]
    checks = [(r["state"], r["check"], r["exit"]) for r in evidence["checks"]]
    reviews = evidence["reviews"]
    if (checks != expected or set(reviews) != {"behavior", "operations"}
            or any(r["pass"] is not True or not r["reason"].strip() for r in reviews.values())):
        raise ValueError("incomplete checks or reviews")
    return factory.digest(evidence)


def execute(job, target):
    """Execute one fixed command without a shell. Limit detailed diagnostics to local logs."""
    start = time.monotonic()
    folder = target / job.id
    log = target / (job.id + ".log")
    command = [sys.executable, "-I", "-B", str(ROOT / "factory.py")]
    result = {"status": "failed"}
    stage = "policy"
    try:
        if factory.digest(factory.policy(job.policy)) != factory.digest(job.config):
            raise ValueError("policy changed")
        if job.demo:
            command += ["demo"]
        else:
            command += ["--policy", str(job.policy), "build", str(job.issue), "--approve", job.approval]
        command += ["--out", str(folder)]
        stage = "build"
        with log.open("xb") as stream:
            result["log"] = log.name
            process = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=stream,
                                     stderr=subprocess.STDOUT, env={} if job.demo else None)
        if process.returncode:
            result["error"] = f"factory exited {process.returncode}"
        else:
            stage = "evidence"
            digest = validate_evidence(job, folder)
            result.update(status="passed", evidence=f"{job.id}/evidence.json", evidence_sha256=digest)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, factory.Stop) as error:
        result["error"] = f"{stage} failed ({type(error).__name__})"
    result["elapsed_ms"] = round((time.monotonic() - start) * 1000)
    return result


def checkpoint(target, report):
    temp = target / ".summary.tmp"
    temp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    os.replace(temp, target / "summary.json")


def run(jobs, workers, limit, target):
    mode = "demo" if all(job.demo for job in jobs) else "live"
    report = summary(jobs, workers, limit, mode)
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    target = target.resolve()
    report["directory"] = str(target)
    checkpoint(target, report)
    remaining = iter(zip(jobs, report["tasks"]))
    active = {}
    stopped = False
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while True:
            while not stopped and len(active) < workers:
                entry = next(remaining, None)
                if entry is None:
                    break
                job, row = entry
                row["status"] = "running"
                checkpoint(target, report)
                active[pool.submit(execute, job, target)] = row
            if not active:
                break
            done, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in done:
                row = active.pop(future)
                try:
                    row.update(future.result())
                except Exception as error:
                    row.update(status="failed", error=f"worker failed ({type(error).__name__})")
                if row["status"] != "passed":
                    stopped = True
            checkpoint(target, report)
    for _, row in remaining:
        row.update(status="skipped", error="An earlier task failed")
    checkpoint(target, report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("batch", help="local JSON manifest or the literal demo")
    parser.add_argument("--run", action="store_true", help="build approved live tasks with the specified budget")
    parser.add_argument("--out", type=Path, help="new private evidence directory")
    args = parser.parse_args(argv)
    try:
        if args.batch == "demo":
            if args.run:
                raise ValueError("demo is offline, omit --run")
            out = args.out or Path("runs") / ("parallel-" + uuid.uuid4().hex[:12])
            report = run(demo_jobs(), 2, 0, out)
        else:
            if args.run != bool(args.out):
                raise ValueError("use --run and --out together or omit both for preview")
            jobs, workers, limit = load_manifest(Path(args.batch), args.run)
            report = (run(jobs, workers, limit, args.out) if args.run
                      else summary(jobs, workers, limit, "preview"))
    except (OSError, ValueError, TypeError, KeyError, factory.Stop) as error:
        print(f"Batch stopped: {ascii(str(error))}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(any(row["status"] != "passed" for row in report["tasks"]) and report["mode"] != "preview")


if __name__ == "__main__":
    sys.exit(main())
