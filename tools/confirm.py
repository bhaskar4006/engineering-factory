"""Check one frozen finalist against a baseline on a fixed batch of fresh pairs."""
import argparse
import csv
import json
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from hashlib import sha256
from math import comb
from pathlib import Path
from statistics import median

if __package__:
    from .lab import label, positive, read_csv, report_values
else:
    from lab import label, positive, read_csv, report_values

FIELDS = {"baseline", "candidate", "metric", "direction", "pairs", "minimum_gain_pct",
          "max_loss_pct"}
PLAN_BYTES = 4096
DATA_BYTES = 256 * 1024


def sign_tail(n: int, wins: int) -> Fraction:
    """One-sided P[Binomial(n, .5) >= wins]. Count ties as misses."""
    if not 0 <= wins <= n:
        raise ValueError("invalid win count")
    return Fraction(sum(comb(n, i) for i in range(wins, n + 1)), 1 << n)


def required(n: int) -> int:
    """Smallest strict-win count reaching a one-sided 5% test."""
    if type(n) is not int or not 5 <= n <= 256:
        raise ValueError("plan 5 to 256 independent pairs")
    tail = 0
    for wins in range(n, -1, -1):
        tail += comb(n, wins)
        if 20 * tail > 1 << n:
            return wins + 1
    raise AssertionError("invalid binomial tail")


def unique(items):
    obj = dict(items)
    if len(items) != len(obj):
        raise ValueError("duplicate plan keys")
    return obj


def read_plan(raw):
    if len(raw) > PLAN_BYTES:
        raise ValueError("limit plans to 4 KiB")
    try:
        plan = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_float=Decimal)
    except (InvalidOperation, RecursionError) as err:
        raise ValueError("invalid plan") from err
    if not isinstance(plan, dict) or set(plan) != FIELDS:
        raise ValueError("use the exact fields in examples/lab/plan.json")
    required(plan["pairs"])
    for key in ("metric", "baseline", "candidate"):
        if not isinstance(plan[key], str):
            raise ValueError("use short metric and version labels")
        label(plan[key])
    columns = ("case", "metric", plan["baseline"], plan["candidate"], "checks")
    if len(set(columns)) < len(columns):
        raise ValueError("use distinct, non-reserved baseline and candidate names")
    if plan["direction"] not in ("higher", "lower"):
        raise ValueError("choose higher or lower")
    for key in ("minimum_gain_pct", "max_loss_pct"):
        n = plan[key]
        if type(n) not in (int, Decimal) or not 0 <= n <= 100:
            raise ValueError("use percentage limits from 0 to 100")
        plan[key] = positive(str(n)) if n else Fraction(0)
    return plan, ",".join(columns)


def decision(planned, observed, wins, needed):
    if wins + planned - observed < needed:
        return "KEEP", ("the remaining pairs cannot reach the target" if observed < planned
                        else "too few pairs cleared the minimum gain")
    if observed < planned:
        return "HOLD", "finish the planned batch even if the early results look good"
    return "DISCUSS", "check independence, representativeness and real-world costs"


def preview(plan_bytes):
    plan, _ = read_plan(plan_bytes)
    n = plan["pairs"]
    needed = required(n)
    return report_values({"plan": plan, "plan_sha256": sha256(plan_bytes).hexdigest(),
                          "wins_required": needed, "misses_to_stop": n - needed + 1})


def compare(plan_bytes, data):
    if len(data) > DATA_BYTES:
        raise ValueError("limit paired results to 256 KiB")
    plan, header = read_plan(plan_bytes)
    n = plan["pairs"]
    needed = required(n)
    gains = {}
    failures = 0
    for case, metric, before, after, checks in read_csv(data, header):
        if label(case) in gains or len(gains) == n:
            raise ValueError("use unique cases and stay within the frozen batch size")
        if metric != plan["metric"] or checks not in ("pass", "fail"):
            raise ValueError("use the planned metric and pass/fail for required checks")
        a, b = positive(before), positive(after)
        gain = 100 * (b - a) / a
        gains[case] = gain if plan["direction"] == "higher" else -gain
        failures += checks == "fail"
    worst = min(gains, key=gains.get)
    wins = sum(g > plan["minimum_gain_pct"] for g in gains.values())
    count = len(gains)
    result, reason = decision(n, count, wins, needed)
    if failures:
        result, reason = "STOP", "a required check failed"
    elif gains[worst] < -plan["max_loss_pct"]:
        result, reason = "STOP", "a case exceeded the loss limit"
    return report_values({
        "decision": result, "reason": reason, "plan": plan,
        "plan_sha256": sha256(plan_bytes).hexdigest(), "data_sha256": sha256(data).hexdigest(),
        "observed": count, "wins": wins, "wins_required": needed, "failed_checks": failures,
        "worst_case": worst, "worst_gain_pct": gains[worst],
        "median_gain_pct": median(gains.values()),
        "p_one_sided": sign_tail(n, wins) if count == n else None,
    })


def bounded(path, limit):
    with path.open("rb") as source:
        return source.read(limit + 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="frozen JSON plan")
    parser.add_argument("csv", type=Path, nargs="?", help="omit to preview the decision rule")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        raw = bounded(args.plan, PLAN_BYTES)
        report = compare(raw, bounded(args.csv, DATA_BYTES)) if args.csv else preview(raw)
    except (csv.Error, OSError, ValueError) as err:
        parser.error(str(err))
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
        return
    p = report["plan"]
    if not args.csv:
        print(f"{p['metric']}  {p['baseline']} → {p['candidate']}  {p['direction']} is better")
        print(f"Require {report['wins_required']} of {p['pairs']} gains above "
              f"{p['minimum_gain_pct']:g}% and no loss above {p['max_loss_pct']:g}%.")
        print(f"Keep the baseline after {report['misses_to_stop']} misses. "
              "No early success. Run all required checks.")
        print("Plan SHA-256", report["plan_sha256"])
        return
    print(f"{report['decision']}  {report['reason']}")
    print(f"{p['metric']}  {p['baseline']} → {p['candidate']}  {report['observed']}/{p['pairs']} pairs")
    print(f"{report['wins']} above {p['minimum_gain_pct']:g}% gain, {report['wins_required']} required")
    print(f"Median gain {report['median_gain_pct']:.3g}%   worst {report['worst_case']} "
          f"{report['worst_gain_pct']:+.3g}%   failed checks {report['failed_checks']}")
    if report["p_one_sided"] is not None:
        print(f"One-sided exact binomial p = {report['p_one_sided']:.5g}")
    print("Advisory only. Fresh, independent pairs and a fixed plan are required.")


if __name__ == "__main__":
    main()
