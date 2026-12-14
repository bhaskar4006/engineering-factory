"""Pair two fixed search rules on 40 synthetic training and evaluation windows.

From the project root run python3 -m benchmarks.exploration
CSV goes to standard output. Results never change the scheduler.
"""
import csv
from statistics import median
import sys

from tools import iterate as it


def compare(train_seed, eval_seed, used):
    cases = it.synthetic(train_seed)
    it.reserve(used, cases)
    full = it.search(cases, "synthetic")
    short = it.search(cases, "synthetic", stop_on_record=True)
    count = len(short["rounds"])
    it.ci.check(short["rounds"] == full["rounds"][:count], "inconsistent trial prefix")

    # Freeze both choices before generating this pair's separate evaluation builds.
    early, late = [it.Policy(**run["selected_policy"]) for run in (short, full)]
    future = it.synthetic(eval_seed)
    it.reserve(used, future)
    a = it.assess(early, future)
    b = a if early == late else it.assess(late, future)
    return {
        "train_seed": train_seed, "eval_seed": eval_seed,
        "saved": len(full["rounds"]) - count, "early_round": short["selected_round"],
        "full_round": full["selected_round"],
        "early_pass": int(not a["gate_failures"]), "full_pass": int(not b["gate_failures"]),
        "early_gain_pct": round(a["score"]["median_gain_pct"], 6),
        "full_gain_pct": round(b["score"]["median_gain_pct"], 6),
    }


def summary(rows):
    return {
        "pairs": len(rows),
        "median_trials_saved": median(row["saved"] for row in rows),
        "same_policy": sum(row["early_round"] == row["full_round"] for row in rows),
        "early_passes": sum(row["early_pass"] for row in rows),
        "full_passes": sum(row["full_pass"] for row in rows),
        "both_pass": sum(row["full_pass"] and row["early_pass"] for row in rows),
        "early_higher_median": sum(row["early_gain_pct"] > row["full_gain_pct"] for row in rows),
        "full_higher_median": sum(row["early_gain_pct"] < row["full_gain_pct"] for row in rows),
    }


def main():
    used = set()
    rows = [compare(71480100 + i, 71490100 + i, used) for i in range(40)]
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    print(summary(rows), file=sys.stderr)


if __name__ == "__main__":
    main()
