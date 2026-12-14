"""Reconcile recorded model responses locally. No API calls or billing access."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal, localcontext
import json
from pathlib import Path
import re
import sys

LIVE_RESPONSES = 3  # One builder and two reviews per successfully completed build.
MODEL = re.compile(r"[A-Za-z0-9._:/-]{1,200}")
JOB = re.compile(r"[a-z][a-z0-9-]{0,39}")
TOKEN_FIELDS = ("input_tokens", "cached_tokens", "output_tokens")


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def decode(text):
    row = json.loads(text, object_pairs_hook=unique, parse_float=Decimal)
    if not isinstance(row, dict):
        raise ValueError("expected a JSON object")
    return row


def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("expected a regular file of at most 8 MiB")
    return path.read_bytes()


def prices(path):
    if path is None:
        return None
    data = decode(read(path))
    rates = data.get("usd_per_million_tokens")
    if len(data) != 1 or not isinstance(rates, dict) or not rates:
        raise ValueError("expected usd_per_million_tokens with at least one model")
    for model, row in rates.items():
        if (not MODEL.fullmatch(model) or not isinstance(row, dict)
                or set(row) != {"input", "cached_input", "output"}):
            raise ValueError("each exact model needs input, cached_input and output rates")
        for value in row.values():
            if (type(value) not in (int, Decimal) or not 0 <= value <= 10**9
                    or Decimal(value).as_tuple().exponent < -12):
                raise ValueError("rates must be finite nonnegative numbers up to 1e9, max 12 places")
    return rates


def inventory(root, single, problems):
    """Infer expected response counts only from completion records."""
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected a run directory, batch directory or usage.jsonl")
    summary = root / "summary.json"
    evidence = root / "evidence.json"
    jobs = {}
    if not single and summary.exists():
        meta = decode(read(summary))
        mode, tasks = meta.get("mode"), meta.get("tasks")
        if mode not in ("demo", "live") or not isinstance(tasks, list) or not tasks:
            raise ValueError("expected a live or demo batch summary")
        for row in tasks:
            if not isinstance(row, dict):
                raise ValueError("invalid task in batch summary")
            key, status = row.get("id"), row.get("status")
            if (not isinstance(key, str) or not JOB.fullmatch(key) or key in jobs
                    or status not in ("planned", "running", "passed", "failed", "skipped")):
                raise ValueError("invalid or duplicate task in batch summary")
            expected = LIVE_RESPONSES if mode == "live" and status == "passed" else 0
            jobs[key] = (status, expected if status in ("passed", "skipped") else None)
    elif evidence.exists():
        details = decode(read(evidence))
        mode = details.get("mode")
        if mode not in ("live", "demo", "local"):
            raise ValueError("invalid evidence mode")
        expected = details.get("agent", {}).get("model_calls", LIVE_RESPONSES) if mode == "live" else 0
        if mode == "live" and (type(expected) is not int or not 3 <= expected <= 5):
            raise ValueError("invalid model call count")
        jobs["."] = (mode, expected)

    if (root / "usage.jsonl").exists():
        jobs.setdefault(".", ("unconfirmed", None))
    if not single and (summary.exists() or "." not in jobs):
        for child in sorted(root.iterdir()):
            if child.is_symlink():
                problems.append("Batch contains a symbolic link. Inspect manually.")
            elif child.is_dir() and (child / "usage.jsonl").exists():
                if not JOB.fullmatch(child.name):
                    raise ValueError("invalid job directory name")
                jobs.setdefault(child.name, ("unconfirmed", None))
    return jobs or {".": ("unconfirmed", None)}


def parse_response(line):
    row = decode(line)
    model, resolved = row.get("model"), row.get("resolved_model")
    for value in (model, resolved):
        if value is not None and (not isinstance(value, str) or not MODEL.fullmatch(value)):
            raise ValueError("invalid model name")
    values = [row.get(field) for field in TOKEN_FIELDS]
    for value in values:
        if value is not None and (type(value) is not int or not 0 <= value <= 10**15):
            raise ValueError("invalid token counter")
    inp, cached, out = values
    if inp is not None and cached is not None and cached > inp:
        raise ValueError("cached tokens exceed total input")
    return model, resolved, inp, cached, out, row.get("status") == "completed"


def counts():
    return dict(responses=0, noncompleted=0, incomplete_usage=0, known_input_tokens=0,
                known_cached_tokens=0, known_uncached_tokens=0, known_output_tokens=0,
                priced_responses=0, usd_subtotal=None, rate_keys=set(), fallback_responses=0)


def add(group, parsed, rates):
    model, resolved, inp, cached, out, completed = parsed
    group["responses"] += 1
    group["noncompleted"] += int(not completed)
    group["known_input_tokens"] += inp or 0
    group["known_cached_tokens"] += cached or 0
    group["known_output_tokens"] += out or 0
    if inp is not None and cached is not None:
        group["known_uncached_tokens"] += inp - cached
    if None in (inp, cached, out):
        group["incomplete_usage"] += 1
        return
    if rates is None:
        return
    key = resolved if resolved in rates else model
    if key not in rates:
        return
    rate = rates[key]
    amount = (Decimal(inp - cached) * rate["input"] + Decimal(cached) * rate["cached_input"]
              + Decimal(out) * rate["output"]) / 1_000_000
    group["rate_keys"].add(key)
    group["priced_responses"] += 1
    group["fallback_responses"] += int(key != resolved)
    group["usd_subtotal"] = (group["usd_subtotal"] or Decimal(0)) + amount


def research_inventory(source):
    report = source.with_name(source.name.removesuffix(".usage.jsonl") + ".json")
    if not report.exists():
        return {".": ("unconfirmed", None)}
    meta = decode(read(report))
    n = meta.get("model_calls")
    if meta.get("experiment") != "independent-check-assignment-v1" or type(n) is not int or n < 0:
        raise ValueError("invalid research model count or experiment")
    return {".": ("research", n)}


def reconcile(source, rates=None):
    source = Path(source)
    research = source.name.endswith(".usage.jsonl") and not source.is_dir()
    single = research or (source.name == "usage.jsonl" and not source.is_dir())
    if single and not source.is_file():
        raise ValueError("usage.jsonl does not exist")
    root = source.parent if single else source
    problems = []
    jobs = research_inventory(source) if research else inventory(root, single, problems)
    total, models = counts(), defaultdict(counts)
    invalid = 0
    with localcontext() as context:
        context.prec = 64
        for name, (state, expected) in sorted(jobs.items()):
            folder = root / name
            path = source if single else folder / "usage.jsonl"
            if folder.is_symlink() or path.is_symlink():
                raise ValueError("symbolic links are not allowed for jobs or usage files")
            before = total["responses"]
            if path.exists():
                for i, line in enumerate(read(path).splitlines(), 1):
                    try:
                        parsed = parse_response(line)
                    except (ValueError, RecursionError, ArithmeticError):
                        invalid += 1
                        if invalid <= 5:
                            problems.append(f"{name} line {i} has invalid usage data")
                        continue
                    key = parsed[1] or parsed[0] or "(unknown)"
                    add(models[key], parsed, rates)
                    add(total, parsed, rates)
            seen = total["responses"] - before
            label = "Run" if name == "." else f"Task {name}"
            if expected is None:
                problems.append(f"{label} status {state}. Recorded {seen} responses. Charges may be missing.")
            elif seen != expected:
                problems.append(f"{label} expected {expected} responses, found {seen}")
    if total["incomplete_usage"]:
        problems.append("Some token counts are unknown. Incomplete rows are excluded from the subtotal.")
    if total["noncompleted"]:
        problems.append("Some responses lack completed status. Known usage is still included.")
    if "(unknown)" in models:
        problems.append("Missing model identity.")
    if rates is not None and total["priced_responses"] + total["incomplete_usage"] < total["responses"]:
        problems.append("Some models have no matching rate. Check resolved and requested model IDs.")
    for group in [total, *models.values()]:
        group["rate_keys"] = sorted(group["rate_keys"])
        if group["usd_subtotal"] is not None:
            group["usd_subtotal"] = format(group["usd_subtotal"], "f")
    return dict(coverage="partial" if problems else "reconciled", pricing=rates is not None,
                job_states=dict(Counter(status for status, _ in jobs.values())),
                invalid_rows=invalid, totals=total, models=dict(sorted(models.items())), warnings=problems)


def show(report):
    print("Recorded usage |", report["coverage"], "| jobs", report["job_states"])
    for name, group in [*report["models"].items(), ("TOTAL", report["totals"])]:
        print(f"{name} | {group['responses']} responses | known tokens "
              f"{group['known_input_tokens']} input | {group['known_cached_tokens']} cached | "
              f"{group['known_output_tokens']} output | {group['incomplete_usage']} incomplete counts")
        if report["pricing"]:
            print("  Estimated USD subtotal", group["usd_subtotal"] or "unavailable",
                  "| priced responses", group["priced_responses"],
                  "| requested ID fallback", group["fallback_responses"],
                  "| rates", ", ".join(group["rate_keys"]) or "none")
    if report["invalid_rows"]:
        print("Invalid rows", report["invalid_rows"])
    for warning in report["warnings"]:
        print("Warning —", warning)
    print("Only recorded responses are visible. Check provider billing for actual charges.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path, help="run, batch folder, usage.jsonl or research *.usage.jsonl")
    parser.add_argument("--prices", type=Path, help="USD rates per million tokens, using exact model IDs")
    parser.add_argument("--json", action="store_true", help="print a machine-readable report")
    args = parser.parse_args(argv)
    try:
        report = reconcile(args.source, prices(args.prices))
    except (OSError, ValueError, RecursionError, ArithmeticError) as error:
        print("Reconciliation stopped", ascii(str(error)), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        show(report)
    return int(report["coverage"] == "partial")


if __name__ == "__main__":
    sys.exit(main())
