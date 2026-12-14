"""Screen a single workflow for a supervised trial. This command never promotes it."""
import argparse
import csv
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median
import sys

HEADER = ("workflow,revision,pair,baseline_minutes,assisted_minutes,baseline_review_minutes,"
          "assisted_review_minutes,cost_usd,outcome,unsafe,escape,mature").split(",")


def positive(raw, name, zero=True, *, minimum=Decimal("1e-9"), limit=10**9):
    text = str(raw)
    if len(text) > 64 or not text.isascii() or "_" in text or text.strip() != text:
        raise ValueError("Check " + name)
    try:
        x = Decimal(text)
    except InvalidOperation:
        raise ValueError("Check " + name) from None
    if (not x.is_finite() or not 0 <= x <= limit or (not zero and x == 0)
            or x.as_tuple().exponent < -18 or 0 < x < minimum):
        raise ValueError("Check " + name)
    return x if x else Decimal(0)


def budget_report(cost, cap, covered):
    """A retrospective comparison. Never treat a partial subtotal as headroom."""
    if cap is None:
        return None
    limit = positive(cap, "budget in USD", minimum=0, limit=10**15)
    status = ("OVER" if cost > limit else "AT_LIMIT" if cost == limit
              else "BELOW" if covered else "UNCONFIRMED")
    return dict(status=status, limit_usd=format(limit, "f"), recorded_usd=format(cost, "f"),
                over_by_usd=format(cost - limit, "f") if cost > limit else None)


def assignments(path):
    """Read the original allocation, never reconstructed from completed runs."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("Use a regular assignment list up to 8 MB")
    ids = path.read_text(encoding="utf-8-sig").splitlines()
    if (not ids or len(set(ids)) != len(ids)
            or any(not key or key.strip() != key or not key.isprintable() for key in ids)):
        raise ValueError("Use one unique original pair ID per line in --assigned, without a header")
    return set(ids)


def analyze(path, minimum=20, risk_limit=0.05, gain_target=0.2, *, assigned=None, budget_usd=None):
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
    # The 8 MB input bound, 1e9 row cap and 18 decimal places fit in 40
    # significant digits. Keep comparisons exact, including at the 10% limit.
    with localcontext() as context:
        context.prec = 40
        return summarize(rows, expected, minimum, risk_limit, gain_target, budget_usd)


def summarize(rows, expected, minimum, risk_limit, gain_target, budget_usd):
    target = Fraction(str(gain_target))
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
        cost += positive(r["cost_usd"], "cost", minimum=0)
        unsafe += int(r["unsafe"])
        escaped += int(r["escape"])
        immature += 1 - int(r["mature"])
        accepted += r["outcome"] == "accepted"
        rescued += r["outcome"] == "rescued"
        abandoned += r["outcome"] == "abandoned"
        savings.append(1 - Fraction(b) / Fraction(a))
    if len(versions) != 1:
        raise ValueError("Analyze one workflow revision at a time")
    workflow, revision = versions.pop()
    n = len(rows)
    mismatch = expected is not None and pairs != expected
    # Keep a descriptive comparison for complete legacy CSVs, but require
    # independent coverage evidence for a safety bound or a discussion.
    comparable = not (mismatch or unsafe or escaped or immature or abandoned)
    typical = median(savings) if comparable else None
    aggregate = 1 - Fraction(assisted) / Fraction(base) if comparable else None
    budget = budget_report(cost, budget_usd, expected is not None and not mismatch and not immature)
    upper = (-math.expm1(math.log(.05) / n)
             if comparable and not rescued and expected is not None else None)
    stop = []
    hold = []
    if unsafe or escaped:
        stop.append("Inspect unsafe attempts and escaped defects before another trial")
    if budget and budget["status"] == "OVER":
        stop.append("Recorded incremental spend exceeded the agreed trial budget")
    if review_b * 10 > review_a * 11:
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
    if typical is not None and typical < target:
        hold.append("Typical effort reduction below target")
    if aggregate is not None and 0 < aggregate < target:
        hold.append("Total effort reduction below target")
    return dict(workflow=workflow, revision=revision,
                decision="STOP" if stop else "HOLD" if hold else "DISCUSS",
                reasons=stop + hold, pairs=n, accepted_without_rescue=accepted,
                assigned_pairs=len(expected) if expected is not None else None,
                missing_pairs=len(expected - pairs) if expected is not None else None,
                unexpected_pairs=len(pairs - expected) if expected is not None else None,
                rescued=rescued, abandoned=abandoned, unsafe=unsafe, escaped=escaped, immature=immature,
                baseline_minutes=float(base), assisted_minutes=float(assisted), incremental_usd=float(cost),
                budget=budget,
                baseline_review_minutes=float(review_a), assisted_review_minutes=float(review_b),
                effort_hours_released=float((base - assisted) / 60) if comparable else None,
                median_paired_reduction=float(typical) if comparable else None,
                total_effort_reduction=float(aggregate) if comparable else None,
                total_effort_ratio=float(base / assisted) if comparable else None,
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
    p.add_argument("--gain-target", default="0.20",
                   help="Minimum median paired and total staff effort reductions (default 0.20)")
    p.add_argument("--budget-usd", metavar="USD",
                   help="Agreed incremental spend cap for all pairs. A recorded overrun returns STOP.")
    args = p.parse_args()
    gain = positive(args.gain_target, "gain target", False, minimum=0, limit=1)
    print(json.dumps(analyze(args.csv, args.minimum, args.risk_limit, gain,
                             assigned=args.assigned, budget_usd=args.budget_usd),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, csv.Error, OverflowError) as e:
        sys.exit("Check stopped: " + ascii(str(e)))
