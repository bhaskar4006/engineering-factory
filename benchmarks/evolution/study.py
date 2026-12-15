"""Run from the repository root with python3 -m benchmarks.evolution.study."""
import argparse
import csv
import json
from pathlib import Path
from random import Random
from statistics import fmean

from .history import load
from .ranking import CONTROLS, Project, Rule, reorder
from .search import tune


def table(path, headings, rows):
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(headings)
        writer.writerows(rows)


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def bootstrap(rows):
    rng = Random(4006)
    estimates = sorted(fmean(rng.choices(rows, k=len(rows))) for _ in range(10_000))
    return estimates[249], estimates[9749]


def coverage(project, ref, rule):
    ranks = project.ranks(CONTROLS[ref])
    other = project.ranks(rule)
    return (sum(len(c) == 1 for c in project.test),
            sum(len({e.name for e in c if e.name in ranks}) >= 2 for c in project.test),
            sum(reorder(c, ranks) != reorder(c, other) for c in project.test))


def compare(projects, rule, checkpoint):
    details, changes, tails = [], [], []
    methods = [*CONTROLS, "reference", "checkpoint", "challenger"]
    loss = {k: [] for k in methods}
    p90 = {k: [] for k in methods}
    for project in projects:
        ref = project.reference()
        row = [project.name, *project.sizes, len(project.train), len(project.test), ref]
        row.extend(coverage(project, ref, rule))
        if project.test:
            candidates = dict(CONTROLS, reference=CONTROLS[ref], checkpoint=checkpoint,
                              challenger=rule)
            for k, r in candidates.items():
                score = project.score(project.ranks(r))
                loss[k].append(score.loss)
                p90[k].append(score.p90)
                row.extend((score.loss, score.p90))
            delta = loss["reference"][-1] - loss["challenger"][-1]
            changes.append(delta)
            tails.append(p90["challenger"][-1] - p90["reference"][-1])
            row.append(delta)
        else:
            row.extend([""] * (2 * len(methods) + 1))
        details.append(row)
    if not changes:
        raise ValueError("no failed evaluation cycles to score")
    means = {k: fmean(x) for k, x in loss.items()}
    gain = fmean(changes) / means["reference"]
    passed = len(changes) >= 6 and gain >= 0.05 and fmean(tails) <= 0.02
    summary = {"included_projects": len(changes), "projects": len(projects),
               "mean_loss": means, "mean_p90": {k: fmean(x) for k, x in p90.items()},
               "relative_reduction": gain, "absolute_reduction": fmean(changes),
               "absolute_reduction_interval": bootstrap(changes),
               "p90_change": fmean(tails), "wins": sum(v > 0 for v in changes),
               "ties": changes.count(0.0), "gate": "pilot" if passed else "keep"}
    headings = ["project", "fit_cycles", "later_cycles", "fit_red", "later_red", "reference_rule"]
    headings += ["singleton_red", "two_known_red", "order_changed_red"]
    headings += [k + s for k in methods for s in ("_loss", "_p90")] + ["reduction"]
    return summary, headings, details


def study(data, out, stage):
    choice_path = out / "choice.json"
    if stage == "confirmation":
        choice = json.loads(choice_path.read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    projects = [Project(h) for h in load(data, stage)]
    if stage == "development":
        choice, log, ledger = tune(projects)
        table(out / "search.csv", ["method", "seed", "evaluated", "duplicates",
              "best_at", "loss", *Rule._fields], log)
        names = [p.name for p in projects if p.test]
        table(out / "ledger.csv", ["trial", "loss", *Rule._fields, *names],
              ((i, r.loss, *r.rule, *r.projects) for i, r in enumerate(ledger, 1)))
        save(choice_path, choice)
    rule = Rule(*choice["rule"])
    checkpoint = Rule(*choice["methods"]["checkpoint"]["rule"])
    report, headings, rows = compare(projects, rule, checkpoint)
    report["sha256"] = {p.name: p.digest for p in projects}
    report["rule"] = rule
    if stage == "development":
        report.pop("gate")
    table(out / (stage + ".csv"), headings, rows)
    save(out / (stage + ".json"), report)
    print(stage, choice["method"], rule, report.get("gate", "freeze"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("development", "confirmation"))
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    study(args.data, args.out, args.stage)
