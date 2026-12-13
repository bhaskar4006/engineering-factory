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
    if (not math.isfinite(x) or x > 1e9 or x < 0 or (0 < x < 1e-9) or (not zero and x == 0)):
        raise ValueError("Check " + name)
    return x


def assignments(path):
    """Read the original allocation, never reconstructed from completed runs."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("Use a regular assignment list up to 8 MB")
    ids = path.read_text(encoding="utf-8-sig").splitlines()
    if (not ids or len(set(ids)) != len(ids)
            or any(not key or key.strip() != key or not key.isprintable() for key in ids)):
        raise ValueError("Use one unique original pair ID per line in --assigned, without a header")
    return set(ids)


def analyze(path, minimum=20, risk_limit=0.05, gain_target=0.2, *, assigned=None):
    if not (minimum >= 2 and 0 < risk_limit < 1 and 0 < gain_target < 1):
        raise ValueError("Check sample, safety and time targets")
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("Use a regular CSV up to 8 MB")
    with path.open(encoding="utf8", newline="") as f:
        rows = csv.DictReader(f, strict=True)
        if rows.fieldnames != HEADER:
            raise ValueError("Use the exact example header")
        rows = list(rows)
    if not rows:
        raise ValueError("No trials")
    expected = assignments(assigned) if assigned is not None else None
    pairs = set()
    versions = set()
    savings = []
    base = assisted = review_a = review_b = cost = 0
    unsafe = escaped = accepted = immature = rescued = abandoned = 0
    for r in rows:
        if None in r or not all(v and v.strip() == v and v.isprintable() for v in r.values()):
            raise ValueError("Incomplete trial")
        if r["pair"] in pairs:
            raise ValueError("Duplicate pair ID. Combine retries and failures into one original assignment")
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
        rescued += r["outcome"] == "rescued"
        abandoned += r["outcome"] == "abandoned"
        savings.append(1 - b / a)
    if len(versions) != 1:
        raise ValueError("Analyze one workflow revision at a time")
    workflow, revision = versions.pop()
    n = len(rows)
    mismatch = expected is not None and pairs != expected
    # Keep a descriptive comparison for complete legacy CSVs, but require
    # independent coverage evidence for a safety bound or a discussion.
    comparable = not (mismatch or unsafe or escaped or immature or abandoned)
    typical = median(savings) if comparable else None
    aggregate = 1 - assisted / base if comparable else None
    upper = (-math.expm1(math.log(.05) / n)
             if comparable and not rescued and expected is not None else None)
    stop = []
    hold = []
    if unsafe or escaped:
        stop.append("Inspect unsafe attempts and escaped defects before another trial")
    if review_b > review_a * 1.1:
        stop.append("Review effort grew by more than 10%")
    if assisted >= base:
        stop.append("No total staff time saved")
    if expected is None:
        hold.append("Recorded pairs only. Supply --assigned with the original pair IDs before expanding")
    elif mismatch:
        hold.append("Reconcile missing or unexpected pairs against the original assignments")
    if immature:
        hold.append("Wait for all observation windows")
    if rescued:
        hold.append("Study manual rescues")
    if abandoned:
        hold.append("Abandoned work lacks a comparable outcome")
    if n < minimum:
        hold.append("Below agreed sample floor")
    if upper is not None and upper > risk_limit:
        hold.append("Insufficient evidence for the agreed failure-rate ceiling")
    if typical is not None and typical + 1e-12 < gain_target:
        hold.append("Typical effort reduction below target")
    if aggregate is not None and 0 < aggregate < gain_target - 1e-12:
        hold.append("Total effort reduction below target")
    return dict(workflow=workflow, revision=revision,
                decision="STOP" if stop else "HOLD" if hold else "DISCUSS",
                reasons=stop + hold, pairs=n, accepted_without_rescue=accepted,
                assigned_pairs=len(expected) if expected is not None else None,
                missing_pairs=len(expected - pairs) if expected is not None else None,
                unexpected_pairs=len(pairs - expected) if expected is not None else None,
                rescued=rescued, abandoned=abandoned, unsafe=unsafe, escaped=escaped, immature=immature,
                baseline_minutes=base, assisted_minutes=assisted, incremental_usd=cost,
                baseline_review_minutes=review_a, assisted_review_minutes=review_b,
                effort_hours_released=(base - assisted) / 60 if comparable else None,
                median_paired_reduction=typical, total_effort_reduction=aggregate,
                total_effort_ratio=base / assisted if comparable else None,
                zero_event_upper_95=upper,
                min_zero_event_pairs=max(minimum, math.ceil(math.log(.05) / math.log1p(-risk_limit))),
                warning="Recorded pairs only. Check scope, independence and task mix. Never an approval.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--assigned", type=Path, metavar="FILE",
                   help="Original allocation, one opaque pair ID per line. Required for DISCUSS.")
    p.add_argument("--minimum", type=int, default=20)
    p.add_argument("--risk-limit", type=float, default=.05)
    p.add_argument("--gain-target", type=float, default=.20,
                   help="Minimum median paired and total staff effort reductions (default 0.20)")
    args = p.parse_args()
    print(json.dumps(analyze(args.csv, args.minimum, args.risk_limit, args.gain_target, assigned=args.assigned),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, csv.Error, OverflowError) as e:
        sys.exit("Check stopped: " + ascii(str(e)))
