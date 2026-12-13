"""Build a private, offline program and value review from a trusted JSON register."""
import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
import sys
import math

from dashboard import save
from signals import validate_url

ROOT = Path(__file__).resolve().parent
EXAMPLE = ROOT / "examples/portfolio/plan.json"
IN_FLIGHT = {"Active", "Blocked", "Review"}
VALUE_FIELDS = "baseline_hours actual_hours rate avoided_spend margin cost confidence".split()


def ensure(test, reason):
    if not test:
        raise ValueError(reason)


def unique(entries):
    data = dict(entries)
    ensure(len(entries) == len(data), "Duplicate key")
    return data


def read(path):
    ensure(path.stat().st_size <= 4_000_000, "Input is too large")
    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)


def label(value):
    return isinstance(value, str) and value.strip() and len(value) <= 250 and value.isprintable()


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and abs(value) <= 1e9


def day(value):
    dt = date.fromisoformat(value)
    ensure(dt.isoformat() == value, "Use YYYY-MM-DD")
    return dt


def index(records, fields):
    result = {}
    ensure(isinstance(records, list) and len(records) <= 2000, "Expected list, max 2000 rows")
    for row in records:
        ident = row["id"]
        ensure(set(row) == set(fields.split()), f"Unexpected or missing fields on {ident}")
        ensure(re.fullmatch("[a-z][a-z0-9-]{0,63}", ident) and ident not in result and ident != "none",
               f"Invalid or duplicate ID {ident}")
        result[ident] = row
    return result


def validate(data):
    ensure(set(data) == {"as_of", "currency", "teams", "programs", "work"}, "Unexpected register fields")
    ensure(data["currency"] == "USD", "Use USD")
    today = day(data["as_of"])
    teams = data["teams"]
    ensure(teams and all(label(k) and type(v) is int and v > 0 for k, v in teams.items()), "Invalid team limits")
    ps = index(data["programs"], "id name sponsor goal metric baseline current target due next value")
    ensure(ps, "Supply a program")
    for p in ps.values():
        ensure(all(label(p[k]) for k in ("name", "sponsor", "goal", "metric", "next")), "Missing outcome details")
        day(p["due"])
        ensure(all(number(p[k]) for k in ("baseline", "current", "target"))
               and abs(p["baseline"] - p["target"]) >= 1e-6, "Invalid target or baseline")
        v = p["value"]
        if v is not None:
            ensure(set(v) == set(VALUE_FIELDS) and all(number(x) and x >= 0 for x in v.values())
                   and v["confidence"] <= 1, "Check nonnegative USD inputs and confidence")
    work = index(data["work"], "id program team owner kind title status due updated depends evidence next")
    for item in work.values():
        ensure(item["team"] in teams and (item["program"] is None or item["program"] in ps), "Unknown team or program")
        ensure(all(label(item[k]) for k in ("title", "owner", "next")), "Missing owner, title or next action")
        ensure(item["kind"] in ("Feature", "Research") and item["status"] in IN_FLIGHT | {"Planned", "Done"},
               "Invalid type or status")
        day(item["due"])
        ensure(day(item["updated"]) <= today, "Update is in the future")
        deps = item["depends"]
        ensure(isinstance(deps, list) and set(deps) <= work.keys() and len(set(deps)) == len(deps),
               "Check dependencies")
        url = item["evidence"]
        if url != "":
            validate_url(url)
    pending = {k: set(x["depends"]) for k, x in work.items()}
    while pending:
        ready = {k for k, v in pending.items() if not v}
        ensure(ready, "Dependency cycle")
        pending = {k: deps - ready for k, deps in pending.items() if k not in ready}
    return today, ps, work


def estimate(v):
    hours = v["baseline_hours"] - v["actual_hours"]
    financial = (v["margin"] + v["avoided_spend"]) * v["confidence"] - v["cost"]
    return {"hours": hours, "financial": financial, "capacity": hours * v["rate"]}


def prepare(data, demo=False, batches=(), github=False):
    today, ps, work = validate(data)
    used = set()
    for batch in batches:
        ensure(batch["schema"] == 1 and batch["mode"] == ("demo" if demo else "live"),
               "Cannot mix live, preview and synthetic runs")
        for item in batch["tasks"]:
            key = item["id"]
            ensure(key in work and key not in used, "Unknown or duplicate task in batch")
            used.add(key)
            ensure(item["status"] in ("planned", "running", "passed", "failed", "skipped"), "Unknown batch status")
            if not demo:
                url = f"https://github.com/{item['repo']}/issues/{item['issue']}"
                ensure(work[key]["evidence"].lower() == url.lower(), "Task and batch issue differ")
            work[key]["build"] = item["status"]
    links = sorted({x["evidence"] for x in work.values() if x["evidence"]})
    signals = {}
    if github and links:
        from signals import collect
        signals = collect(links)
        ensure(set(signals) == set(links), "Partial signals")
    data["demo"] = demo
    data["refreshed"] = date.today().isoformat() if signals else None
    load = Counter(x["team"] for x in work.values() if x["status"] in IN_FLIGHT)
    for x in work.values():
        x["signal"] = signals.get(x["evidence"])
        x["flags"] = flags = []
        if not x["program"]:
            flags.append("Unaligned")
        if x.get("build") == "failed":
            flags.append("Build failed")
        if x["signal"] and x["signal"]["checks"].lower() in ("failure", "failed", "error"):
            flags.append("CI failed")
        if x["signal"] and x["status"] == "Done":
            sig = x["signal"]
            finished = (sig["state"] == "MERGED" if x["evidence"].rsplit("/", 2)[-2] == "pull"
                        else sig["state"] == "CLOSED" and sig.get("state_reason") == "COMPLETED")
            if not finished:
                flags.append("Verify completion")
        if x["signal"] and x["signal"]["review"] == "CHANGES_REQUESTED":
            flags.append("Changes requested")
        if any(work[d]["status"] != "Done" for d in x["depends"]):
            flags.append("Waiting" if x["status"] == "Planned" else "Dependency open")
        if x["status"] != "Done":
            if day(x["due"]) < today:
                flags.append("Late")
            if x["status"] == "Blocked":
                flags.append("Blocked")
            if x["status"] in IN_FLIGHT:
                if (today - day(x["updated"])).days >= 5:
                    flags.append("Stale")
                if load[x["team"]] > data["teams"][x["team"]]:
                    flags.append("Over limit")
        if x["status"] == "Done" and not x["evidence"] and not demo:
            flags.append("Evidence missing")
    for k, p in ps.items():
        items = [x for x in work.values() if x["program"] == k]
        p["progress"] = (p["current"] - p["baseline"]) / (p["target"] - p["baseline"])
        reasons = {r for x in items for r in x["flags"] if r != "Waiting"}
        if items and all(x["status"] == "Done" for x in items) and p["progress"] < 1:
            reasons.add("Outcome gap")
        if not items:
            reasons.add("No work")
        if p["progress"] < 0:
            reasons.add("Metric worse")
        if day(p["due"]) < today and p["progress"] < 1:
            reasons.add("Target overdue")
        severe = {"Metric worse", "Target overdue", "Build failed", "CI failed", "Blocked", "Dependency open"}
        p["risks"] = sorted(reasons)
        p["health"] = "Act" if reasons & severe else ("Watch" if reasons else "Clear")
        p["estimate"] = estimate(p["value"]) if p["value"] else None
    return data


def render(data):
    # Avoid HTML parser termination by data. Dynamic labels are added via textContent.
    raw = json.dumps(data, allow_nan=False).replace("<", "\\u003c")
    return (ROOT / "portfolio.html").read_text(encoding="utf8").replace("__REGISTER__", raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--demo", action="store_true")
    src.add_argument("--plan", type=Path)
    parser.add_argument("--batch", type=Path, action="append", default=[])
    parser.add_argument("--github", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    ensure(args.output.suffix == ".html" and args.output.resolve() != ROOT / "portfolio.html", "Choose a report .html path")
    ensure(args.output.resolve() not in [p.resolve() for p in args.batch + ([args.plan] if args.plan else [])],
           "Keep inputs and report separate")
    demo = args.demo or args.plan.resolve() == EXAMPLE.resolve()
    ensure(not (demo and args.github), "Use a real plan for GitHub evidence")
    data = prepare(read(EXAMPLE if demo else args.plan), demo, map(read, args.batch), args.github)
    args.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    save(args.output, render(data))
    print(f"Saved {args.output} with {len(data['programs'])} programs and {len(data['work'])} work items")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, AttributeError, OverflowError) as err:
        sys.exit("Snapshot stopped: " + ascii(str(err)))
