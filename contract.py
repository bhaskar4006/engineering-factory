"""Check a finite safety model exhaustively. No project code is imported or evaluated."""
import argparse
from collections import deque
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys


MAX_BYTES = 65536
MAX_STATES = 50000
MAX_STEPS = 500000
LIMIT = 1_000_000
ROOT = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(n, low=0, high=LIMIT):
    return type(n) is int and low <= n <= high


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def identifier(name):
    return isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}", name)


def read_model(path):
    """Accept one local data file, never Python expressions or executable extensions."""
    path = Path(path)
    require(path.suffix.lower() == ".json" and not path.is_symlink()
            and path.is_file(), "Choose a regular JSON model, not a link")
    require(path.stat().st_size <= MAX_BYTES, "Model exceeds 64 KiB")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        require(stat.S_ISREG(os.fstat(fd).st_mode), "Choose a regular file")
        raw = stream.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "Model exceeds 64 KiB")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique), sha256(raw).hexdigest()


def compile_model(model):
    require(type(model) is dict and set(model) == {"bounds", "initial", "actions", "invariants"},
            "Expected bounds, initial, actions and invariants")
    bounds = model["bounds"]
    require(type(bounds) is dict and 1 <= len(bounds) <= 24
            and all(identifier(k) and number(v, 1) for k, v in bounds.items()),
            "Declare 1 to 24 variables with integer upper bounds from 1 to 1000000")
    names = tuple(sorted(bounds))
    ix = {k: i for i, k in enumerate(names)}
    caps = tuple(bounds[k] for k in names)

    def fields(obj, delta=False):
        require(type(obj) is dict and obj.keys() <= bounds.keys(), "Unknown variable or invalid field map")
        for k, v in obj.items():
            require((number(v, -LIMIT) and v != 0) if delta else number(v, 0, bounds[k]),
                    "Use bounded integers for values and nonzero integers for increments")
        return tuple((ix[k], v) for k, v in obj.items())

    def items(kind, limit):
        rows = model[kind]
        require(type(rows) is list and 1 <= len(rows) <= limit, f"Expected 1 to {limit} {kind}")
        seen = set()
        for row in rows:
            require(type(row) is dict and identifier(row.get("name")) and row["name"] not in seen,
                    f"Use distinct, short identifiers for {kind}")
            seen.add(row["name"])
            yield row

    fields(model["initial"])
    require(model["initial"].keys() == bounds.keys(), "Initialize every variable")
    initial = tuple(model["initial"][k] for k in names)
    actions = []
    for row in items("actions", 64):
        require(set(row) <= {"name", "when", "set", "add"} and "when" in row,
                "Each action needs an explicit when map and a set or add map")
        guard = fields(row["when"])
        writes = fields(row.get("set", {}))
        adds = fields(row.get("add", {}), True)
        require((writes or adds) and set(i for i, _ in writes).isdisjoint(i for i, _ in adds),
                "Update at least one variable, using only one operation per variable")
        actions.append((row["name"], guard, writes, adds))
    rules = []
    for row in items("invariants", 24):
        require(set(row) <= {"name", "sum", "min", "max"} and ("min" in row or "max" in row),
                "An invariant needs sum and at least one inclusive limit")
        terms = row.get("sum")
        require(type(terms) is list and 1 <= len(terms) <= len(names)
                and all(isinstance(k, str) and k in ix for k in terms) and len(set(terms)) == len(terms),
                "Sum must list distinct known variables")
        low, high = row.get("min", 0), row.get("max", LIMIT * len(terms))
        require(number(low, 0, LIMIT * len(terms)) and number(high, low, LIMIT * len(terms)),
                "Invalid invariant limits")
        rules.append((row["name"], tuple(ix[k] for k in terms), low, high))
    return names, caps, initial, actions, rules


def check(model, max_states=25000):
    """Breadth-first reachability, including the initial state and transitions back to old states."""
    require(number(max_states, 1, MAX_STATES), f"Choose 1 to {MAX_STATES} states")
    names, caps, initial, actions, rules = compile_model(model)
    queue = deque([initial])
    parents = {initial: None}
    visited_actions = set()
    examined = steps = terminal = 0
    truncated = None

    def result(status, reason, **details):
        return dict(status=status, reason=reason, states=len(parents), examined=examined,
                    transitions=steps, terminal_states=terminal, max_states=max_states,
                    unused_actions=[a[0] for a in actions if a[0] not in visited_actions], **details)

    def trace(state):
        path = []
        while parents[state] is not None:
            prev, label = parents[state]
            path.append(label)
            state = prev
        return list(reversed(path))

    def violation(state, previous=None, action=None):
        # Check on discovery. A subsequent budget stop must not hide a known witness.
        nonlocal examined
        examined += 1
        for label, terms, low, high in rules:
            value = sum(state[i] for i in terms)
            if not low <= value <= high:
                path = [] if previous is None else trace(previous) + [action]
                return result("VIOLATED", f"{label} fails", rule=label, value=value,
                              state=dict(zip(names, state)), trace=path)
        return None

    failure = violation(initial)
    if failure:
        return failure
    while queue:
        state = queue.popleft()
        enabled = False
        for label, guard, writes, adds in actions:
            if any(state[i] != n for i, n in guard):
                continue
            if steps >= MAX_STEPS:
                return result("INCONCLUSIVE", "Transition budget reached")
            steps += 1
            enabled = True
            visited_actions.add(label)
            new = list(state)
            for i, n in writes:
                new[i] = n
            for i, delta in adds:
                new[i] += delta
            if any(not 0 <= new[i] <= caps[i] for i, _ in adds):
                # An underspecified boundary cannot silently act as a guard.
                truncated = truncated or f"{label} leaves the declared domain"
                continue
            child = tuple(new)
            if child in parents:
                continue
            if len(parents) < max_states:
                parents[child] = (state, label)
                queue.append(child)
            else:
                truncated = truncated or "State budget reached"
            failure = violation(child, state, label)
            if failure:
                return failure
        terminal += int(not enabled)
    if truncated:
        return result("INCONCLUSIVE", truncated)
    if len(visited_actions) != len(actions) or len(parents) == 1:
        return result("INCONCLUSIVE", "No state change or an action was never enabled. Check the model.")
    return result("HOLDS", "All reachable states satisfy the declared safety rules in this model only")


def approved_cases(model, path, digest):
    """Freeze the safety claim and examples independently from proposed transitions."""
    ref, observed = read_model(path)
    require(isinstance(digest, str) and digest == observed, "Reviewed rules digest mismatch")
    core = ("bounds", "initial", "invariants")
    require(type(ref) is dict and set(ref) == {*core, "cases"}, "Invalid reviewed rules file")
    compile_model(model)
    # Validate both objects. Equality alone can confuse True with 1 in Python.
    compile_model({**{k: ref[k] for k in core}, "actions": model["actions"]})
    for field in core:
        require(ref[field] == model[field], f"Candidate changes reviewed {field}")
    cases = ref["cases"]
    require(type(cases) is list and 1 <= len(cases) <= 32, "Expected 1 to 32 required examples")
    seen = set()
    for case in cases:
        require(type(case) is dict and set(case) == {"name", "steps", "expect"}
                and identifier(case["name"]) and case["name"] not in seen,
                "Use a distinct name, steps and expect for every example")
        seen.add(case["name"])
        steps, expect = case["steps"], case["expect"]
        require(type(steps) is list and 1 <= len(steps) <= 128 and all(map(identifier, steps)),
                "Expected 1 to 128 action names in each example")
        require(type(expect) is dict and expect and all(
            k in ref["bounds"] and number(v, 0, ref["bounds"][k]) for k, v in expect.items()),
            "An example must check one or more bounded final values")
    return cases


def replay_case(model, case):
    """Replay by name, separately from the indexed reachability engine."""
    current = model["initial"].copy()
    rows = {a["name"]: a for a in model["actions"]}
    for step in case["steps"]:
        action = rows.get(step)
        if action is None or not action["when"].items() <= current.items():
            return f"Missing or disabled step {step}"
        current.update(action.get("set", {}))
        for name, delta in action.get("add", {}).items():
            current[name] += delta
            if not 0 <= current[name] <= model["bounds"][name]:
                return f"Out of bounds at {step}"
    if not case["expect"].items() <= current.items():
        return "Wrong final values"
    return None


def verify(path, limit, against=None, digest=None):
    require((against is None) == (digest is None), "Supply both --against and --digest")
    model, fingerprint = read_model(path)
    cases = approved_cases(model, against, digest) if against is not None else []
    item = dict(check(model, limit), model_sha256=fingerprint,
                target="digest-matched" if cases else "exploratory")
    if cases:
        item.update(reference_sha256=digest, cases_required=len(cases), cases_checked=0)
        if item["status"] == "HOLDS":
            for case in cases:
                failure = replay_case(model, case)
                item["cases_checked"] += 1
                if failure:
                    item.update(status="VIOLATED", case=case["name"],
                                reason=f"Required example {case['name']} failed. {failure}")
                    break
    return item


def show(label, outcome):
    print(f"{label}  {outcome['status']}  {outcome['reason']}")
    print(f"  {outcome['examined']} state checks, {outcome['transitions']} enabled transitions examined")
    if "reference_sha256" in outcome:
        print("  Matched rules digest", outcome["reference_sha256"])
        print("  Examples checked", outcome["cases_checked"], "of", outcome["cases_required"])
    elif outcome.get("target") == "exploratory":
        print("  Exploratory. The model supplies its own rules.")
    if "trace" in outcome:
        print("  Counterexample", " -> ".join(outcome["trace"]) or "initial state")
        print("  Final state", json.dumps(outcome["state"], sort_keys=True))
    if outcome["unused_actions"] and outcome["status"] == "INCONCLUSIVE":
        print("  Unseen", ", ".join(outcome["unused_actions"]))


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = cli.add_subparsers(dest="action", required=True)
    sub.add_parser("demo", help="Run the two packaged coupon models from the Factory checkout")
    pin = sub.add_parser("fingerprint", help="Print a rules file digest for separate review")
    pin.add_argument("rules", type=Path)
    one = sub.add_parser("check", allow_abbrev=False, help="Check one trusted local JSON model")
    one.add_argument("model", type=Path)
    one.add_argument("--max-states", type=int, default=25000)
    one.add_argument("--against", type=Path, help="Reviewed rules and required examples")
    one.add_argument("--digest", help="SHA-256 of reviewed rules from a separate trusted source")
    one.add_argument("--json", action="store_true")
    args = cli.parse_args(argv)
    try:
        if args.action == "fingerprint":
            print(read_model(args.rules)[1])
            return 0
        if args.action == "demo":
            folder = ROOT / "examples" / "contracts"
            pin = "23e742f6840944c890b47754efd486f25018eeddb055c0669ee5886792714413"
            outcomes = []
            for label in ("split", "atomic"):
                item = verify(folder / (label + ".json"), 25000, folder / "rules.json", pin)
                show(label, item)
                outcomes.append(item["status"])
            print("Expected demonstration only. Replay the failure against the application and its storage.")
            return 0 if outcomes == ["VIOLATED", "HOLDS"] else 2
        item = verify(args.model, args.max_states, args.against, args.digest)
        if args.json:
            print(json.dumps(item, sort_keys=True))
        else:
            show("Contract", item)
        return {"HOLDS": 0, "VIOLATED": 1, "INCONCLUSIVE": 2}[item["status"]]
    except (OSError, ValueError, RecursionError) as exc:
        print("Contract check stopped", ascii(str(exc)), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
