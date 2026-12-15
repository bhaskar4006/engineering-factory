"""Descriptive checks after the original decision. Never search on these results."""
import argparse
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from .history import Check, History
from .ranking import Project, Rule
from .study import compare, save, table


def google(path):
    """Group shards by test, change and stage, then by earliest launch hour."""
    names, groups = {}, {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.reader(stream):
            if not row:
                continue
            name, change, stage, status, launch, ms, _, _, _, _ = row
            label = names.setdefault(name, str(len(names)))
            day, hour, minute, second = map(int, launch.split(":"))
            start = ((day * 24 + hour) * 60 + minute) * 60 + second
            key = label, int(change), stage
            fail = {"FAILED": True, "PASSED": False}[status]
            if key not in groups:
                groups[key] = (start, int(ms), fail)
            else:
                first, total, failed = groups[key]
                groups[key] = (min(start, first), total + int(ms), failed or fail)
    slots = defaultdict(list)
    for (label, _, _), (first, total, failed) in groups.items():
        slots[first // 3600].append((first, Check(label, max(total, 1) * 10**6, failed)))
    cycles = tuple(tuple(c for _, c in sorted(items, key=lambda pair: pair[0]))
                   for _, items in sorted(slots.items()))
    return History("google", cycles, hashlib.sha256(path.read_bytes()).hexdigest())


def sensitivity(path):
    with path.open(encoding="utf-8") as stream:
        rows = [r for r in csv.DictReader(stream) if int(r["later_red"])]

    def summarize(records):
        def mean(key, weight):
            return sum(float(r[key]) * weight(r) for r in records) / sum(map(weight, records))
        return {"projects": len(records), "red": sum(int(r["later_red"]) for r in records),
                "different_order": sum(int(r["order_changed_red"]) for r in records),
                "by_project": {m: mean(m + "_loss", lambda r: 1) for m in ("reference", "challenger")},
                "by_cycle": {m: mean(m + "_loss", lambda r: int(r["later_red"]))
                             for m in ("reference", "challenger")}}

    return {"all": summarize(rows),
            "ten_red_each": summarize([r for r in rows if min(int(r[k]) for k in
                                      ("fit_red", "later_red")) >= 10]),
            "without_two_largest_gains": summarize(sorted(rows, key=lambda r: float(r["reduction"]))[:-2])}


def stress(path, out):
    choice = json.loads((out / "choice.json").read_text(encoding="utf-8"))
    history = google(path)
    report, headings, rows = compare([Project(history)], Rule(*choice["rule"]),
                                     Rule(*choice["methods"]["checkpoint"]["rule"]))
    report.pop("gate")  # A single additional dataset cannot meet the six-project requirement.
    report.pop("absolute_reduction_interval")
    report.update(sha256=history.digest, groups=sum(map(len, history.cycles)))
    table(out / "google.csv", headings, rows)
    save(out / "stress.json", {"google": report, "confirmation": sensitivity(out / "confirmation.csv")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("google_gzip", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    stress(args.google_gzip, args.out)
