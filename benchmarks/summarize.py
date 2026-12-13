"""Check the planned ten-block comparison. Read a completed CSV without running Docker."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
from statistics import median
import sys

if __package__:
    from .checks import FIELDS, SCENARIOS, order
else:
    from checks import FIELDS, SCENARIOS, order


def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 32_768:
        raise ValueError("Use a small regular CSV file")
    with path.open(newline="", encoding="utf8") as stream:
        data = list(csv.reader(stream, strict=True))
    if len(data) != 41 or data[0] != list(FIELDS):
        raise ValueError("Expected the original header and all 40 pairs")
    rows = []
    for i, (case, jobs) in enumerate(order(10), 1):
        verdict = "verified" if case in ("valid", "with-design") else "rejected"
        row = data[i]
        if len(row) != len(FIELDS) or row[:4] != [str(i), case, str(jobs[0]), verdict]:
            raise ValueError(f"Unexpected order or verdict at pair {i}")
        if not all(v.isascii() and v.isdigit() and 1 <= len(v) <= 9 and v[0] != "0" for v in row[4:]):
            raise ValueError(f"Check the elapsed milliseconds for pair {i}")
        rows.append((case, jobs[0], int(row[4]), int(row[5])))
    return rows


def profile(rows):
    n = len(rows)
    p95 = (95 * n + 99) // 100 - 1
    reductions = [Fraction(a - b, a) for _, _, a, b in rows]
    pairs = {}
    for key, index in (("one", 2), ("two", 3)):
        values = sorted(row[index] for row in rows)
        pairs[key] = {"median_ms": median(values), "p95_ms": values[p95]}
    return dict(n=n, faster=sum(r > 0 for r in reductions), tied=sum(r == 0 for r in reductions),
                median_reduction=median(reductions), **pairs)


def summarize(path):
    rows = read(path)
    pooled = profile(rows)
    by_case = {case: profile([r for r in rows if r[0] == case]) for case in SCENARIOS}
    gates = dict(paired_median=pooled["median_reduction"] >= Fraction(15, 100),
                 both_good_cases=all(by_case[name]["median_reduction"] > 0 for name in ("valid", "with-design")),
                 pooled_tail=pooled["two"]["p95_ms"] * 10 <= pooled["one"]["p95_ms"] * 11)
    return dict(pooled=pooled, by_case=by_case,
                by_first={str(n): profile([r for r in rows if r[1] == n]) for n in (1, 2)},
                criteria=gates, meets_timing_criteria=all(gates.values()))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        report = summarize(args.path)
    except (ValueError, OSError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, default=float))
    return 0 if report["meets_timing_criteria"] else 1


if __name__ == "__main__":
    sys.exit(main())
