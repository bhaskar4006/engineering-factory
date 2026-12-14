"""One optional, offline comparison after deployment. No release authorization or action."""
import argparse
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
import json
import os
from pathlib import Path
import re
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import digest
from tools import pipeline
from tools.release import unique_fields

EXAMPLES = Path(__file__).resolve().parents[1] / "examples/canary"
EXIT = {"DEPLOYED_UNVERIFIED": 3, "INSUFFICIENT_EVIDENCE": 3, "CONCERN": 1, "WITHIN_POLICY": 0}
METRICS = {"error_ppm": "error_rate", "p95_ms": "p95", "p99_ms": "p99"}
IDENTITY = "repo target key release deployment_id deployed_at"


class Invalid(ValueError):
    """Only static diagnostic strings should be printed."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def fields(obj, names, *, partial=False):
    keys = set(names.split())
    require(isinstance(obj, dict) and (set(obj) <= keys if partial else set(obj) == keys),
            "Check the fields against the version 1 examples.")


def integer(value, low=0, high=2**53-1):
    return type(value) is int and low <= value <= high


def read(path, limit=64_000):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= limit,
            "Use a bounded regular file without links.")
    with path.open("rb") as src:
        data = src.read(limit + 1)
    require(len(data) <= limit, "Input exceeds the size limit.")

    def reject(_):
        raise Invalid("Non-finite numbers are invalid.")

    result = json.loads(data.decode("utf8"), object_pairs_hook=unique_fields, parse_constant=reject,
                        parse_float=Decimal)
    require(isinstance(result, dict), "Expected a JSON object.")
    return result


def instant(value):
    require(isinstance(value, str) and "T" in value, "Expected a timestamp with a timezone.")
    return datetime.fromisoformat(pipeline.timestamp(value))


def utc(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def validate(policy):
    fields(policy, "schema source deployment control_release measurement journey warmup_seconds "
           "window_seconds max_age_seconds min_requests canary_basis_points split_tolerance_basis_points "
           "ceilings increases")
    target = policy["deployment"]
    fields(target, IDENTITY)
    require(integer(policy["schema"], 1, 1) and pipeline.name(target["target"])
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*", target["repo"])
            and re.fullmatch("[a-f0-9]{40}-[a-f0-9]{12}", target["key"])
            and pipeline.valid_sha(target["release"]) and integer(target["deployment_id"], 1)
            and pipeline.valid_sha(policy["control_release"]) and policy["control_release"] != target["release"]
            and pipeline.name(policy["measurement"]) and pipeline.name(policy["journey"]),
            "Check the deployment identity, distinct control and measurement definitions.")
    share = policy["canary_basis_points"]
    require(integer(policy["warmup_seconds"], 0, 86400) and integer(policy["window_seconds"], 1, 86400)
            and integer(policy["max_age_seconds"], 1, 86400) and integer(policy["min_requests"], 100)
            and integer(share, 1, 9999)
            and integer(policy["split_tolerance_basis_points"], 0, min(share, 10000-share)-1),
            "Check the window, freshness, sample floor and traffic split.")
    for kind in ("ceilings", "increases"):
        limits = policy[kind]
        fields(limits, "error_ppm p95_ms p99_ms")
        require(integer(limits["error_ppm"], 0, 1_000_000)
                and integer(limits["p95_ms"]) and integer(limits["p99_ms"])
                and (kind == "increases" or limits["p95_ms"] <= limits["p99_ms"]),
                "Use nonnegative integer limits in errors per million and milliseconds.")


def deployment(state, policy, now, synthetic):
    """Never use the PR source, history or a green title as deployment evidence."""
    validate(policy)
    d = policy["deployment"]
    require(integer(state["version"], 1, 1) and state["mode"] == policy["source"]
            and state["mode"] in (("demo",) if synthetic else ("github", "offline"))
            and state["repo"] == d["repo"] and state["target"] == d["target"]
            and state["errors"] == [] and isinstance(state["changes"], list),
            "Use the correct trusted pipeline snapshot without errors.")
    matches = [item for item in state["changes"] if item["key"] == d["key"]]
    require(len(matches) == 1, "Select exactly one current change key.")
    item = matches[0]
    deployed, snapshot = instant(d["deployed_at"]), instant(state["updated"])
    require(pipeline.valid_sha(item["sha"]) and d["key"].startswith(item["sha"] + "-")
            and item["release"] == d["release"] and item["errors"] == []
            and item["evidence"]["errors"] == [] and (item["source"] is None or item["source"]["errors"] == [])
            and instant(item["time"]) <= deployed <= snapshot <= now and instant(item["checked"]) == snapshot,
            "Snapshot is inconsistent with the selected release or timestamps.")
    pr = item["pr"]
    if pr is None:
        require(item["number"] is None and item["release"] == item["sha"], "Direct push lineage is incomplete.")
    else:
        require(integer(item["number"], 1) and pr["head"] == item["sha"] and pr["merged"] is True
                and pr["closed"] is True and pr["merge_sha"] == item["release"] and instant(pr["time"]) <= deployed,
                "Confirm the exact merged revision.")
    require(item["status"] == pipeline.summarize(item, d["target"])[0] == "Deployed",
            "Only an evidenced current Deployed status can be checked.")
    data = item["evidence"]
    require(all(row["state"] in pipeline.STATES and instant(row["time"]) <= snapshot
                for row in data["runs"] + data["deployments"]), "Unknown or future pipeline evidence.")
    rows = [row for row in data["deployments"] if row["name"] == d["target"]]
    require(len(rows) == 1, "Expected one matching target.")
    active = rows[0]
    require(active["state"] == "success" and integer(active["id"], 1) and active["id"] == d["deployment_id"]
            and active["time"] == d["deployed_at"] and active.get("task", "deploy") == "deploy"
            and active.get("transient", False) is False and instant(active.get("created", active["time"])) <= deployed,
            "Deployment identity or successful completion does not match.")
    for other in state["changes"]:
        if other is item:
            continue
        for row in other["evidence"]["deployments"]:
            if row["name"].casefold() == d["target"].casefold():
                when = instant(row["time"])
                require(when < deployed,
                        "A newer or ambiguous target deployment needs investigation.")
                # Receipt attempts are scoped to a push. Only native GitHub deployment IDs order across SHAs.
                if state["mode"] == "github" and "Receipt" not in (active.get("origin"), row.get("origin")):
                    require(integer(row["id"], 1) and row["id"] < active["id"],
                            "A competing GitHub deployment exists on this target.")
    return deployed, snapshot


def metric(value):
    if integer(value):
        return value
    if (type(value) in (Decimal, float) and Decimal(str(value)).is_finite()
            and 0 <= value <= 2**53-1 and -6 <= Decimal(str(value)).as_tuple().exponent <= 15):
        return Fraction(Decimal(str(value)))
    return None


def cohort(section, expected, policy, signals):
    if section is None:
        signals.add("coverage")
        return 0, {}
    fields(section, "release complete requests errors p95_ms p99_ms", partial=True)
    if section.get("release") != expected:
        signals.add("attribution")
        return 0, {}
    total, failed = section.get("requests"), section.get("errors")
    if section.get("complete") is not True or not integer(total, policy["min_requests"]):
        signals.add("coverage")
        return 0, {}
    values = {"error_ppm": Fraction(failed * 1_000_000, total) if integer(failed, 0, total) else None,
              "p95_ms": metric(section.get("p95_ms")), "p99_ms": metric(section.get("p99_ms"))}
    if None not in (values["p95_ms"], values["p99_ms"]) and values["p95_ms"] > values["p99_ms"]:
        values["p95_ms"] = values["p99_ms"] = None
    for field, value in values.items():
        if value is None:
            signals.update(("coverage", METRICS[field]))
    return total, {k: v for k, v in values.items() if v is not None}


def number(value):
    return "unavailable" if value is None else f"{float(value):.10g}"


def counts(section):
    if not section or not integer(section.get("requests")):
        return "unavailable"
    errors = section.get("errors")
    failed = errors if integer(errors, 0, section["requests"]) else "unknown"
    return f"{section['requests']} ({failed} failed)"


def compare(policy, obs, start, end, lines):
    signals = set()
    concern = False
    release = policy["deployment"]["release"]
    journey = obs.get("journey") or {}
    fields(journey, "name release at outcome", partial=True)
    if (journey.get("name") == policy["journey"] and journey.get("release") == release
            and journey.get("at") and start <= instant(journey["at"]) < end
            and journey.get("outcome") in ("passed", "failed")):
        lines.append("Candidate journey " + journey["outcome"])
        if journey["outcome"] == "failed":
            concern = True
            signals.add("journey")
    else:
        signals.add("journey")
        lines.append("Candidate journey unconfirmed")
    a, control = cohort(obs.get("control"), policy["control_release"], policy, signals)
    b, canary = cohort(obs.get("canary"), release, policy, signals)
    expected, tolerance = policy["canary_basis_points"], policy["split_tolerance_basis_points"]
    comparable = bool(a and b and obs.get("comparable") is True and
                      abs(b*10000 - (a+b)*expected) <= (a+b)*tolerance)
    if not comparable:
        signals.add("traffic")
    lines.append(f"Requests • control {counts(obs.get('control'))} • candidate {counts(obs.get('canary'))}"
                 f" • minimum {policy['min_requests']} each")
    actual = f"{100*b/(a+b):.3f}%" if a and b else "unavailable"
    lines.append(f"Candidate share {actual} • expected {expected/100:g}% ± {tolerance/100:g} percentage points")
    for field, code in METRICS.items():
        x, y = control.get(field), canary.get(field)
        limit, delta = policy["ceilings"][field], policy["increases"][field]
        diff = y - x if comparable and x is not None and y is not None else None
        breaches = []
        if x is not None and x > limit:
            breaches.append("control")
            signals.add("control")
        if y is not None and y > limit:
            breaches.append("candidate")
        if diff is not None and diff > delta:
            breaches.append("increase")
        if breaches:
            signals.add(code)
            concern = True
        suffix = " • exceeded " + ", ".join(breaches) if breaches else ""
        lines.append(f"{field} • control {number(x)} • candidate {number(y)} • ceiling {limit}"
                     f" • change {number(diff)} • allowed increase {delta}" + suffix)
    return ("CONCERN" if concern else "INSUFFICIENT_EVIDENCE" if signals else "WITHIN_POLICY"), sorted(signals)


def _assess(state, policy, observations, now, synthetic):
    require(now.utcoffset() is not None, "Expected a timezone-aware assessment time.")
    now = now.astimezone(UTC)
    deployed, snapshot = deployment(state, policy, now, synthetic)
    receipt = dict(schema=1, kind="service_window", synthetic=synthetic, **policy["deployment"],
                   snapshot_at=state["updated"], assessed_at=utc(now), window_end=None, expires_at=None,
                   policy_sha256=digest(policy), verdict="DEPLOYED_UNVERIFIED", signals=[])
    lines = [f"Deployment {receipt['deployment_id']} • {receipt['release']} • {receipt['deployed_at']}",
             f"Snapshot {receipt['snapshot_at']} • assessed {receipt['assessed_at']}",
             "Policy SHA-256 " + receipt["policy_sha256"]]
    if observations is None:
        return receipt, lines + ["No health observations supplied."]
    fields(observations, "schema deployment policy_sha256 measurement start end exported_at comparable "
           "journey control canary", partial=True)
    require(integer(observations["schema"], 1, 1) and
            digest(observations["deployment"]) == digest(policy["deployment"]),
            "Observations identify a different deployment.")
    receipt["verdict"] = "INSUFFICIENT_EVIDENCE"
    if (observations.get("policy_sha256") != receipt["policy_sha256"]
            or observations.get("measurement") != policy["measurement"]):
        receipt["signals"] = ["attribution"]
        return receipt, lines + ["Policy or measurement definition could not be confirmed."]
    start = deployed + timedelta(seconds=policy["warmup_seconds"])
    end = start + timedelta(seconds=policy["window_seconds"])
    if (not all(observations.get(k) for k in ("start", "end", "exported_at"))
            or instant(observations["start"]) != start or instant(observations["end"]) != end
            or not end <= instant(observations["exported_at"]) <= now or end > snapshot):
        receipt["signals"] = ["window"]
        return receipt, lines + ["Confirm the fixed interval, export time and a snapshot after the window."]
    expires = end + timedelta(seconds=policy["max_age_seconds"])
    receipt.update(window_end=utc(end), expires_at=utc(expires))
    lines.append(f"Window {utc(start)} to {utc(end)} • expires {utc(expires)}")
    if now >= expires:
        receipt["signals"] = ["freshness"]
        return receipt, lines + ["Window expired. Do not infer current health."]
    receipt["verdict"], receipt["signals"] = compare(policy, observations, start, end, lines)
    return receipt, lines


def assess(state, policy, observations=None, *, now=None):
    """Return a minimal receipt and human-readable observations for one trusted snapshot."""
    return _assess(state, policy, observations, now or datetime.now(UTC), False)


def demo():
    state = pipeline.demo()
    return _assess(state, read(EXAMPLES / "policy.json"), read(EXAMPLES / "observations.json"),
                   instant(state["updated"]) + timedelta(seconds=1), True)


def save(path, receipt):
    payload = json.dumps(receipt, indent=2, allow_nan=False) + "\n"
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf8") as out:
        out.write(payload)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("demo", "check"):
        cmd = sub.add_parser(name, allow_abbrev=False)
        cmd.add_argument("--receipt", type=Path, help="Optional new private JSON file")
        if name == "check":
            cmd.add_argument("--state", type=Path, required=True)
            cmd.add_argument("--policy", type=Path, required=True)
            cmd.add_argument("--observations", type=Path, help="One trusted control and candidate export")
    args = parser.parse_args(argv)
    try:
        receipt, lines = (demo() if args.command == "demo" else
                          assess(read(args.state, 16_000_000), read(args.policy),
                                 read(args.observations) if args.observations else None))
        if args.receipt:
            save(args.receipt, receipt)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError,
            RecursionError, OverflowError, ArithmeticError) as exc:
        reason = str(exc) if isinstance(exc, Invalid) else "Check the input files and choose a new receipt path."
        print("Cannot assess this deployment.", reason, file=sys.stderr)
        return 2
    print(("SIMULATION • " if receipt["synthetic"] else "") + receipt["verdict"])
    print(*lines, sep="\n")
    if receipt["signals"]:
        print("Signals • " + ", ".join(receipt["signals"]))
    if receipt["verdict"] == "CONCERN":
        print("Investigate the flagged indicators with the service owner.")
    print("One observation only. No release authorization or action.")
    return 0 if receipt["synthetic"] else EXIT[receipt["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
