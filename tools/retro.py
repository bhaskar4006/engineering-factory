"""Manual, offline retrospective for one closed UTC month or ISO week."""
import argparse
from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "retro"
DEFAULT = Path("reports/retro")
ACTIONS = {
    "unclear_acceptance": "Add one passing example and one counterexample to the task brief.",
    "missing_context": "Point the brief to one verified package root and its contract.",
    "scope_creep": "Write down one explicit non-goal before editing.",
    "missed_regression": "Reserve a previously missed edge case for an independent check.",
    "late_feedback": "Try the fastest relevant check first, keeping every required check.",
}
CRITERIA = {"min_items": 10, "min_affected": 3, "min_days": 2, "min_pairs": 12,
            "min_fewer": 3, "min_reduction_pct": 25, "max_effort_increase_pct": 10}
COUNTS = ("pairs", "fixed", "introduced", "both", "other_regressions",
          "baseline_minutes", "trial_minutes")


class Stop(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Stop(message)


def period(month=None, week=None, today=None):
    today = today or datetime.now(timezone.utc).date()
    require(month is None or week is None, "Choose a month or an ISO week.")
    try:
        if week is not None:
            require(re.fullmatch(r"[0-9]{4}-W[0-9]{2}", week), "Use YYYY-Www.")
            start = date.fromisocalendar(int(week[:4]), int(week[-2:]), 1)
            end = start + timedelta(days=6)
            label = week
        else:
            if month is None:
                month = (today.replace(day=1) - timedelta(days=1)).isoformat()[:7]
            require(re.fullmatch(r"[0-9]{4}-[0-9]{2}", month), "Use YYYY-MM.")
            start = date.fromisoformat(month + "-01")
            end = start.replace(day=monthrange(start.year, start.month)[1])
            label = month
    except Stop:
        raise
    except (ValueError, OverflowError) as exc:
        raise Stop("Invalid calendar period.") from exc
    require(end < today, "Use a completed UTC month or ISO week.")
    return {"period": label, "from": start.isoformat(), "through": end.isoformat(),
            "days": (end - start).days + 1}


def fields(data, expected):
    require(type(data) is dict and set(data) == set(expected),
            "Use only the documented fields. Remove names, notes and other metadata.")


def number(value):
    require(type(value) is int and 0 <= value <= 10_000_000, "Use nonnegative whole counts.")


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return sha256(encoded).hexdigest()


def select(data, window):
    fields(data, ("period", "items", "problems"))
    require(data["period"] == window["period"], "Input period differs from requested period.")
    number(data["items"])
    problems = data["problems"]
    require(type(problems) is dict and problems.keys() <= ACTIONS.keys(),
            "Use only the problem categories in the template.")
    choices = []
    for name, row in problems.items():
        fields(row, ("affected", "days"))
        n, days = row["affected"], row["days"]
        number(n)
        number(days)
        require(n <= data["items"] and days <= min(window["days"], n) and bool(n) == bool(days),
                "Inconsistent affected-item or distinct-day count.")
        if n >= CRITERIA["min_affected"] and days >= CRITERIA["min_days"]:
            choices.append((-n, -days, name))
    result = dict(window=window, criteria=CRITERIA, decision="KEEP", candidate=None,
                  reason="No problem repeated often enough.")
    if data["items"] < CRITERIA["min_items"]:
        result["reason"] = "Too few completed items for a proposal."
    elif choices:
        name = min(choices)[2]
        result.update(decision="PROPOSE", candidate=name, reason=ACTIONS[name])
    record = {"observations": data, "selection": result}
    return record | {"selection_sha256": digest(record)}


def evaluate(record, trial):
    selected = record["selection"]
    require(selected["decision"] == "PROPOSE", "This period has no candidate.")
    fields(trial, (*COUNTS, "selection_sha256", "fresh_cases", "same_checks"))
    require(trial["selection_sha256"] == record["selection_sha256"],
            "Holdout belongs to another selection.")
    require(trial["fresh_cases"] is True and trial["same_checks"] is True,
            "Use fresh paired cases with identical acceptance checks.")
    for name in COUNTS:
        number(trial[name])
    fixed, new, both = trial["fixed"], trial["introduced"], trial["both"]
    require(fixed + new + both <= trial["pairs"] and trial["other_regressions"] <= trial["pairs"],
            "Inconsistent paired counts.")
    effort, cost = trial["baseline_minutes"], trial["trial_minutes"]
    require(min(effort, cost, trial["pairs"]) > 0, "Use a positive sample size and active minutes.")
    before, after = fixed + both, new + both
    if trial["other_regressions"] or after > before:
        decision, reason = "ROLLBACK", "Quality worsened. End the trial and restore the previous workflow."
    elif cost * 100 > effort * (100 + CRITERIA["max_effort_increase_pct"]):
        decision, reason = "ROLLBACK", "Effort rose over 10%. Restore the previous workflow."
    elif trial["pairs"] < CRITERIA["min_pairs"]:
        decision, reason = "KEEP", "Insufficient paired cases. Retain the previous workflow."
    elif (before - after < CRITERIA["min_fewer"] or
          (before - after) * 100 < before * CRITERIA["min_reduction_pct"]):
        decision, reason = "KEEP", "No meaningful reduction. Retain the previous workflow."
    else:
        decision, reason = "DISCUSS", "Review the evidence with a peer before any change."
    outcomes = dict(pairs=trial["pairs"], fixed=fixed, introduced=new, persistent=both,
                    unaffected=trial["pairs"] - fixed - new - both)
    caution = ("Inspect every newly affected case. Stop the trial and restore the previous "
               "workflow for any serious harm, even if the total improves.") if new else None
    return dict(decision=decision, reason=reason, candidate=selected["candidate"],
                before=before, after=after, outcomes=outcomes, caution=caution, holdout=trial)


def unique(entries):
    data = dict(entries)
    require(len(data) == len(entries), "Duplicate JSON fields.")
    return data


def reject_fraction(_):
    raise Stop("Only whole counts are supported.")


def load(path):
    require(path.is_file() and not path.is_symlink(), "Use a regular local JSON file.")
    with path.open("rb") as source:
        raw = source.read(16385)
    require(len(raw) <= 16384, "File exceeds 16 KiB.")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                          parse_constant=reject_fraction, parse_float=reject_fraction)
    except Stop:
        raise
    except (ValueError, RecursionError):
        raise Stop("Invalid UTF-8 JSON.") from None


def write(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w",
                   encoding="utf8") as stream:
        json.dump(data, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def save(root, record):
    if not any(row["affected"] for row in record["observations"]["problems"].values()):
        return None  # An untouched template or quiet period consumes no reporting slot.
    require(not root.is_symlink(), "Use a private local report directory.")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = root / record["selection"]["window"]["period"]
    folder.mkdir(mode=0o700, exist_ok=False)
    write(folder / "selection.json", record)
    if record["selection"]["candidate"]:
        template = dict.fromkeys(COUNTS)
        template.update(selection_sha256=record["selection_sha256"], fresh_cases=False, same_checks=False)
        write(folder / "holdout.template.json", template)
    return folder


def verify(path, today=None):
    require(path.name == "selection.json" and not path.parent.is_symlink(),
            "Use the original period directory and selection.json.")
    label = path.parent.name
    window = period(week=label, today=today) if "-W" in label else period(month=label, today=today)
    data = load(path)
    fields(data, ("observations", "selection", "selection_sha256"))
    record = select(data["observations"], window)
    require(digest(record) == digest(data), "Selection changed. Leave the original record intact.")
    return record


def show(record):
    result = record["selection"]
    print(result["window"]["period"], result["decision"], result["reason"])


def main(argv=None, today=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("demo", help="show a synthetic example without writing files")
    for name in ("template", "run"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        scope = cmd.add_mutually_exclusive_group()
        scope.add_argument("--month", metavar="YYYY-MM", help="default is the last completed UTC month")
        scope.add_argument("--week", metavar="YYYY-Www", help="a completed ISO week")
        if name == "run":
            cmd.add_argument("input", type=Path)
            cmd.add_argument("--out", type=Path, default=DEFAULT)
    check = commands.add_parser("evaluate", help="record one human-supplied paired comparison")
    check.add_argument("selection", type=Path)
    check.add_argument("holdout", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.mode in ("template", "run"):
            window = period(args.month, args.week, today)
            if args.mode == "template":
                problems = {name: {"affected": 0, "days": 0} for name in ACTIONS}
                print(json.dumps(dict(period=window["period"], items=0, problems=problems), indent=2))
                return 0
            record = select(load(args.input), window)
            if save(args.out, record) is None:
                print(window["period"], "PREVIEW • KEEP • No affected changes reported. Nothing saved.")
                return 0
            show(record)
            print("Saved selection.json in the period directory.")
            if record["selection"]["candidate"]:
                print("Use holdout.template.json to record an independent comparison.")
            return 0
        if args.mode == "demo":
            print("Synthetic example • no files written")
            record = select(load(EXAMPLES / "month.json"), period("2024-02"))
            show(record)
            result = evaluate(record, load(EXAMPLES / "holdout.json"))
        else:
            record = verify(args.selection, today)
            result = evaluate(record, load(args.holdout))
            write(args.selection.parent / "evaluation.json", result)
        counts = result["outcomes"]
        print(f"{result['before']} → {result['after']} affected cases across "
              f"{counts['pairs']} pairs • {result['decision']}")
        print(f"Fixed {counts['fixed']} • introduced {counts['introduced']} • "
              f"unaffected {counts['unaffected']} • persistent {counts['persistent']}")
        if result["caution"]:
            print(result["caution"])
        print(result["reason"])
        return 0
    except FileExistsError:
        print("Period or evaluation already recorded. Existing results are unchanged.", file=sys.stderr)
    except Stop as exc:
        print("Stopped.", exc, file=sys.stderr)
    except OSError:
        print("Local input or output unavailable. Check the file and permissions.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
