"""Screen a single workflow for a supervised trial. This command never promotes it."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median
import sys

HEADER = ("workflow,revision,pair,baseline_minutes,assisted_minutes,baseline_review_minutes,"
          "assisted_review_minutes,cost_usd,outcome,unsafe,escape,mature").split(",")


def positive(raw, name, zero=True):
    x = float(raw)
    if not math.isfinite(x) or x < 0 or (not zero and x == 0):
        raise ValueError("Check " + name)
    return x


def analyze(path, minimum=20, risk_limit=0.05, gain_target=0.2):
    if not (minimum >= 2 and 0 < risk_limit < 1 and 0 < gain_target < 1):
        raise ValueError("Check sample, safety and time targets")
    if path.stat().st_size > 8_000_000:
        raise ValueError("CSV exceeds 8 MB")
    with path.open(encoding="utf8", newline="") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != HEADER:
            raise ValueError("Use the exact example header")
        rows = list(rows)
    if not rows:
        raise ValueError("No trials")
    pairs = set()
    versions = set()
    savings = []
    base = assisted = review_a = review_b = cost = 0
    unsafe = escaped = accepted = immature = 0
    for r in rows:
        if None in r or not all(v and v.strip() == v for v in r.values()) or r["pair"] in pairs:
            raise ValueError("Duplicate or incomplete trial")
        pairs.add(r["pair"])
        versions.add((r["workflow"], r["revision"]))
        a = positive(r["baseline_minutes"], "baseline effort", False)
        b = positive(r["assisted_minutes"], "assisted effort", False)
        ra = positive(r["baseline_review_minutes"], "baseline review")
        rb = positive(r["assisted_review_minutes"], "assisted review")
        if ra > a or rb > b:
            raise ValueError("Review is included in total effort")
        if r["outcome"] not in ("accepted", "rescued", "abandoned"):
            raise ValueError("Unrecognized outcome")
        if any(r[k] not in ("0", "1") for k in ("unsafe", "escape", "mature")):
            raise ValueError("Use 0 or 1 for event flags")
        base += a
        assisted += b
        review_a += ra
        review_b += rb
        cost += positive(r["cost_usd"], "cost")
        unsafe += int(r["unsafe"])
        escaped += int(r["escape"])
        immature += 1 - int(r["mature"])
        accepted += r["outcome"] == "accepted"
        savings.append(1 - b / a)
    if len(versions) != 1:
        raise ValueError("Analyze one workflow revision at a time")
    workflow, revision = versions.pop()
    n = len(rows)
    upper = None if unsafe or escaped or immature else -math.expm1(math.log(.05) / n)
    stop = []
    hold = []
    if unsafe or escaped:
        stop.append("Inspect unsafe attempts and escaped defects before another trial")
    if review_b > review_a * 1.1:
        stop.append("Review effort grew by more than 10%")
    if assisted >= base:
        stop.append("No total staff time saved")
    if immature:
        hold.append("Wait for all observation windows")
    if accepted < n:
        hold.append("Study rescues and abandoned work")
    if n < minimum:
        hold.append("Below agreed sample floor")
    if upper is not None and upper > risk_limit:
        hold.append("Insufficient evidence for the agreed failure-rate ceiling")
    if median(savings) + 1e-12 < gain_target:
        hold.append("Typical effort reduction below target")
    return dict(workflow=workflow, revision=revision,
                decision="STOP" if stop else "HOLD" if hold else "DISCUSS",
                reasons=stop + hold, pairs=n, accepted_without_rescue=accepted,
                unsafe=unsafe, escaped=escaped, immature=immature,
                effort_hours_released=(base - assisted) / 60, incremental_usd=cost,
                median_paired_reduction=median(savings), total_effort_ratio=base / assisted,
                zero_event_upper_95=upper,
                min_zero_event_pairs=max(minimum, math.ceil(math.log(.05) / math.log1p(-risk_limit))),
                warning="A screening estimate under independent representative trials. Never an approval.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--minimum", type=int, default=20)
    p.add_argument("--risk-limit", type=float, default=.05)
    p.add_argument("--gain-target", type=float, default=.20)
    args = p.parse_args()
    print(json.dumps(analyze(args.csv, args.minimum, args.risk_limit, args.gain_target),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, csv.Error, OverflowError) as e:
        sys.exit("Check stopped: " + ascii(str(e)))
