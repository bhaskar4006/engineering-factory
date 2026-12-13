"""Offline experiment runner. No network, commands from input, or policy changes."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from datetime import date
from hashlib import sha256
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import re
from statistics import fmean, median
import sys
from time import perf_counter_ns
from zipfile import ZIP_DEFLATED, ZipFile


CHECKS = "build,check,seconds,result"
PILOT = "team,phase,date,eligible,reviewed,median_minutes,rework,escalations,load_minutes,stop"
EXAMPLES = Path(__file__).resolve().parent / "examples" / "lab"
TARGET = 20  # Minimum practical improvement, percent.
MIN_PAIRS = 10
MIN_REVIEWS = 20
MAX_RATIO = 1.10
MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 100_000


def read_csv(data: bytes, schema: str):
    """Accept only the declared columns. Avoid echoing input on parse errors."""
    rows = csv.reader(StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    columns = schema.split(",")
    if next(rows, []) != columns:
        raise ValueError(f"expected CSV header {schema}")
    seen = False
    for line, row in enumerate(rows, 2):
        if line > MAX_ROWS + 1:
            raise ValueError("limit each dataset to 100,000 rows")
        if len(row) != len(columns):
            raise ValueError(f"row {line} has the wrong column count")
        seen = True
        yield row
    if not seen:
        raise ValueError("empty dataset")


def label(value: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}", value):
        raise ValueError("use short, pseudonymous ASCII labels")
    return value


def count(value: str) -> int:
    if not re.fullmatch(r"[0-9]{1,15}", value):
        raise ValueError("expected a non-negative whole number")
    return int(value)


def positive(value: str) -> float:
    try:
        n = float(value)
    except ValueError:
        raise ValueError("expected a duration in the declared units") from None
    if not 1e-9 <= n <= 1e9:
        raise ValueError("expected a finite, positive duration between 1e-9 and 1e9")
    return n


def p90(values):
    return sorted(values)[math.ceil(0.90 * len(values)) - 1]


def paired(before, after):
    """Median paired percent reduction and a conservative sign-based interval."""
    deltas = sorted(100 * (a - b) / a for a, b in zip(before, after, strict=True))
    n = len(deltas)
    # Largest k with P[Binomial(n, .5) < k] <= .025. Endpoints are 1-based.
    tail, term, k, denominator = 0, 1, 0, 1 << n
    while 40 * (tail + term) <= denominator:
        tail += term
        k += 1
        term = term * (n - k + 1) // k
    return {
        "pairs": n,
        "wins": sum(x > 0 for x in deltas),
        "median_reduction_pct": median(deltas),
        "interval_pct": [deltas[k - 1], deltas[-k]] if k else None,
        "p90": [p90(before), p90(after)],
    }


def verdict(summary, breaches, sufficient):
    if not sufficient:
        return "HOLD", ["collect more matched observations"]
    if summary["p90"][1] > MAX_RATIO * summary["p90"][0]:
        breaches.append("p90 increase exceeds 10%")
    if breaches:
        return "STOP", breaches
    if (summary["median_reduction_pct"] < TARGET or not summary["interval_pct"]
            or summary["interval_pct"][0] <= 0):
        return "KEEP", ["improvement is too small or inconsistent"]
    return "DISCUSS", ["review confounders and ask the team before a reversible next step"]


def parse_checks(data):
    runs = {}
    last = -1
    for build, name, elapsed, result in read_csv(data, CHECKS):
        index = count(build)
        if index < last:
            raise ValueError("use contiguous builds in chronological order")
        last = index
        run = runs.setdefault(index, {})
        if name in run or result not in ("pass", "fail"):
            raise ValueError("expected one pass/fail result per build and check")
        run[label(name)] = (positive(elapsed), result == "fail")
    first = list(next(iter(runs.values())))
    if len(runs) < 2 or len(first) < 2:
        raise ValueError("need at least two builds and two independent checks")
    if any(list(run) != first for run in runs.values()):
        raise ValueError("require all checks in the same baseline order on every build")
    return first, list(runs.values())


def first_failure(run, order):
    elapsed = 0.0
    for name in order:
        seconds, failed = run[name]
        elapsed += seconds
        if failed:
            return elapsed
    return None


def red_times(runs, order):
    return [t for run in runs if (t := first_failure(run, order)) is not None]


def order_report(data):
    baseline, runs = parse_checks(data)
    cut = 3 * len(runs) // 5
    train, test = runs[:cut], runs[cut:]
    costs = {name: fmean(r[name][0] for r in train) for name in baseline}
    # Add-one smoothing. All checks retain the same training sample count.
    priority = {
        name: (1 + sum(r[name][1] for r in train)) / costs[name] for name in baseline
    }
    choices = {
        "current": baseline,
        "shortest": sorted(baseline, key=costs.get),
        "failure_per_second": sorted(baseline, key=priority.get, reverse=True),
    }
    # Lock the winner before looking at later builds. Prefer current on ties.
    scores = {key: sum(red_times(train, order)) for key, order in choices.items()}
    winner = min(scores, key=scores.get)
    proposed = choices[winner]
    before, after = red_times(test, baseline), red_times(test, proposed)
    training_red = len(red_times(train, baseline))
    report = {
        "experiment": "serial-check-order",
        "train_builds": cut, "train_red": training_red, "holdout_builds": len(test),
        "holdout_red": len(before), "train_total_failure_seconds": scores,
        "rule": winner, "current": baseline, "proposed": proposed,
    }
    enough = training_red >= MIN_PAIRS and len(before) >= MIN_PAIRS
    if before:
        report.update(paired(before, after))
        report["mean_seconds"] = [fmean(before), fmean(after)]
    decision, reasons = verdict(report, [], enough)
    if decision == "DISCUSS" and fmean(after) >= fmean(before):
        decision, reasons = "KEEP", ["mean time to first failure did not improve"]
    return dict(report, decision=decision, reasons=reasons)


def parse_pilot(data):
    teams = defaultdict(lambda: {"baseline": {}, "pilot": {}})
    for row in read_csv(data, PILOT):
        team, phase, day, total, done, wait, rework, escalations, load, stop = row
        if phase not in ("baseline", "pilot") or stop not in ("0", "1"):
            raise ValueError("phase must be baseline or pilot and stop must be 0 or 1")
        try:
            when = date.fromisoformat(day)
        except ValueError:
            raise ValueError("expected a valid ISO date") from None
        phases = teams[label(team)]
        if when.isoformat() != day or any(when in dates for dates in phases.values()):
            raise ValueError("expected one YYYY-MM-DD row per team and day")
        total, done, rework, escalations = map(count, (total, done, rework, escalations))
        if not total or done > total or max(rework, escalations) > total:
            raise ValueError("need eligible work and consistent review and event counts")
        if not done and (wait or load != "0"):
            raise ValueError("use blank median and zero load when reviewed is zero")
        phases[phase][when] = {
            "eligible": total, "reviewed": done, "rework": rework,
            "escalations": escalations, "stop": stop == "1",
            "minutes": positive(wait) if done else None,
            "load": positive(load) if done else 0,
        }
    return teams


def team_report(team, phases):
    base, pilot = phases["baseline"], phases["pilot"]
    if base and pilot and max(base) >= min(pilot):
        raise ValueError("pilot dates must follow the baseline window")
    windows = [base, pilot]
    report = {"experiment": "review-rotation", "team": team, "days": [len(w) for w in windows]}
    for field in ("eligible", "reviewed", "rework", "escalations", "load"):
        report[field] = [sum(row[field] for row in w.values()) for w in windows]
    if any(row["stop"] for row in pilot.values()):
        return dict(report, decision="STOP", reasons=["pilot stop signal"])
    pending = []
    if not base or not pilot:
        pending.append("missing window")
    if report["eligible"] != report["reviewed"]:
        pending.append("incomplete follow-up, include all eligible reviews")
    # Compare Monday with Monday, in order of appearance within each window.
    days = [sorted(w, key=lambda day: (day.weekday(), day)) for w in windows]
    if [d.weekday() for d in days[0]] != [d.weekday() for d in days[1]]:
        pending.append("weekday counts differ, review the sampling plan")
    if pending:
        return dict(report, decision="HOLD", reasons=pending)
    waits = [[w[d]["minutes"] for d in dates] for w, dates in zip(windows, days)]
    report.update(paired(*waits))
    report["daily_medians_minutes"] = [median(times) for times in waits]
    issues = []
    for field in ("rework", "escalations", "load"):
        first, last = report[field]
        n0, n1 = report["eligible"]
        report[field + "_per_review"] = [first / n0, last / n1]
        if field == "load":
            if last > first * MAX_RATIO or last / n1 > first / n0 * MAX_RATIO:
                issues.append("total or per-review effort grew by more than 10%")
        elif last * n0 > first * n1:
            issues.append(field + " rate increased")
    sufficient = min(report["eligible"]) >= MIN_REVIEWS and len(base) >= MIN_PAIRS
    decision, reasons = verdict(report, issues, sufficient)
    return dict(report, decision=decision, reasons=reasons)


def analyze(mode, data):
    if len(data) > MAX_BYTES:
        raise ValueError("limit each dataset to 16 MiB")
    results = ([order_report(data)] if mode == "order" else
               [team_report(t, p) for t, p in sorted(parse_pilot(data).items())])
    return {"sha256": sha256(data).hexdigest(), "reports": results}


def measure(stream):
    """Run independent checks on controlled in-memory release archive fixtures."""
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(CHECKS.split(","))
    body = bytes(range(256)) * 512
    for build in range(1, 61):
        buffer = BytesIO()
        with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("bundle", body if build % 17 else body[:-1])
            archive.writestr("manifest", json.dumps({"schema": int(build % 5 != 0)}))
            archive.comment = b"release" if build % 2 else b"snapshot"
        with ZipFile(buffer) as archive:
            checks = {
                "payload": lambda: archive.read("bundle") == body,
                "schema": lambda: json.loads(archive.read("manifest"))["schema"] == 1,
                "tag": lambda: archive.comment == b"release",
            }
            for name, check in checks.items():
                start = perf_counter_ns()
                ok = check()
                elapsed = max(1, perf_counter_ns() - start)
                writer.writerow([build, name, f"{elapsed / 1e9:.9f}", "pass" if ok else "fail"])


def show(result):
    print("Dataset SHA-256", result["sha256"])
    for report in result["reports"]:
        r = report
        print(f"\n{r.get('team', 'Serial checks')}  |  {r['decision']}  |  {', '.join(r['reasons'])}")
        if "team" in r:
            print("  baseline → pilot   days", r["days"], "  reviews", r["reviewed"],
                  "of", r["eligible"], "  rework", r["rework"], "  escalations", r["escalations"],
                  "  effort (min)", r["load"])
            if "daily_medians_minutes" in r:
                a, b = r["daily_medians_minutes"]
                print(f"  Median daily wait (min) {a:.1f} → {b:.1f}")
        else:
            print(f"  Failed builds   training {r['train_red']}/{r['train_builds']}"
                  f"   holdout {r['holdout_red']}/{r['holdout_builds']}")
            print("  Selected", r["rule"], "  order", " → ".join(r["proposed"]))
            if "mean_seconds" in r:
                a, b = r["mean_seconds"]
                print(f"  Mean first failure on held-out red builds (s) {a:.5g} → {b:.5g}")
        if "pairs" in r:
            ci = r["interval_pct"]
            interval = "unavailable" if not ci else f"[{ci[0]:.1f}%, {ci[1]:.1f}%]"
            a, b = r["p90"]
            print(f"  Paired reduction {r['median_reduction_pct']:.1f}%   interval {interval}"
                  f"   wins {r['wins']}/{r['pairs']}   p90 {a:.5g} → {b:.5g}")
    print("  Advisory only. Review assumptions in docs/lab.md.\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("measure", help="print timed release-check traces as CSV")
    for name, help_text in [
        ("demo", "analyze synthetic examples"),
        ("order", "replay serial check order on CSV history"),
        ("team", "compare matched review windows in a CSV file"),
    ]:
        cmd = commands.add_parser(name, help=help_text)
        if name != "demo":
            cmd.add_argument("csv", type=Path)
        cmd.add_argument("--json", action="store_true", help="print structured results")
    args = parser.parse_args(argv)
    if args.mode == "measure":
        measure(sys.stdout)
        return
    demo = args.mode == "demo"
    files = ([("order", EXAMPLES / "checks.csv"), ("team", EXAMPLES / "pilot.csv")]
             if demo else [(args.mode, args.csv)])
    try:
        results = []
        for mode, path in files:
            with path.open("rb") as source:
                results.append(analyze(mode, source.read(MAX_BYTES + 1)))
    except (csv.Error, OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps({"synthetic_demo": demo, "datasets": results}, indent=2, allow_nan=False))
    else:
        if demo:
            print("SYNTHETIC EXAMPLES • Replace with local data before making decisions.\n")
        for result in results:
            show(result)


if __name__ == "__main__":
    main()
