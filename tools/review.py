"""Optional, offline change-risk screen for a human decision. Never grants approval."""
import argparse
import ast
from datetime import UTC, datetime, timedelta
import difflib
import json
import os
from pathlib import Path
import re
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.agent import FIELDS, identity
import factory as f
from tools.release import unique_fields

ROOT = Path(__file__).resolve().parents[1]
LIMITS = dict(max_age_hours=24, max_changed_lines=20, max_complexity=4, max_nesting=2)
POLICY = {"version", "author_approval", "scope", "maintainer", "repo", "cwd",
          "inputs", "editable", "factory_policy_sha256", "design_sha256", *LIMITS}
ANSWERS = dict(contract="", alternative="", complexity="", behavior="unknown", risk="unknown",
               ci="unknown", ci_evidence="")
CHECKS = [("base", "regression", 0), ("base", "acceptance", 1),
          ("candidate", "regression", 0), ("candidate", "acceptance", 0)]
EXIT = {"AUTHOR_ELIGIBLE": 0, "PEER_REVIEW": 1, "BLOCK": 2}
# These are referral hints, never proof that a scope is safe. Treat identifiers
# as words so that e.g. book authors and clocks do not match auth and lock.
SENSITIVE = re.compile(
    r"(?:auth(?:n|z|entic\w*|oriz\w*|oris\w*)?|acl|access|permission|role|admin\w*|token|session|"
    r"secret|password|credential|encrypt\w*|decrypt\w*|security|privacy|oauth|jwt|sso|identity|"
    r"payment|billing|invoice|ledger|refund|financial|bank\w*|payroll|credit|debit|tax|salary|"
    r"transaction|account|currency|payout|loan|settlement|medical|patient|clinical|healthcare|prescription|"
    r"dosage|personal|sensitive|pii|consent|redact\w*|anonymi[zs]\w*|tenant|signin|login|audit|crypto\w*|"
    r"geolocation|location|coordinate|membership|operator|elevated|privilege|entitlement|invitation|"
    r"production|failover|outage|traffic|backup|restor\w*|cutover|retention|delet\w*|purge|legal|"
    r"migrat\w*|schema|database|sql|gateway|deploy\w*|infra(?:structure)?|workflow|terraform|"
    r"socket|network|https?|request|thread\w*|async\w*|parallel\w*|lock(?:ing|ed)?|worker|queue|"
    r"retr(?:y|ies|ied|ying)|timeout|concurr\w*|webhook|cach(?:e|ing|ed)|subprocess)s?")


def sensitive(text):
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", text)
    terms = re.findall(r"[^\W\d_]+", identity(words))
    return any(SENSITIVE.fullmatch(w) for w in terms) or any(
        pair in {("sign", "in"), ("log", "in"), ("home", "address"), ("on", "call")}
        for pair in zip(terms, terms[1:]))


TEST_FILE = re.compile(r"(^|/)(tests?|test_[^/]*|[^/]+_test\.py|conftest\.py)(/|$)", re.I)
UNKNOWN = re.compile(
    r"\b(tbd|todo|unknown|placeholder|n/?a|unsure|unverified|pending|unassigned|unset|"
    r"to be (?:assigned|determined|confirmed)|lorem ipsum|fill (?:this )?in|your name)\b", re.I)


class Block(ValueError):
    """Only constant, private-data-free reasons should be surfaced."""


def require(value, reason):
    if not value:
        raise Block(reason)


def strict(data):
    obj = json.loads(data, object_pairs_hook=unique_fields)
    f.encode(obj)  # Reject non-finite numbers.
    return obj


def regular(path, size=256_000):
    path = Path(path)
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= size,
            "Expected a bounded regular local file. Check paths and links.")
    with path.open("rb") as source:
        raw = source.read(size + 1)
    require(len(raw) <= size, "Input exceeds the review budget.")
    return raw


def read(path):
    return strict(regular(path).decode("utf8"))


def save(path, obj):
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w",
                   encoding="utf8") as out:
        json.dump(obj, out, indent=2, allow_nan=False)
        out.write("\n")


def digest_ok(value):
    return isinstance(value, str) and bool(re.fullmatch("[0-9a-f]{64}", value)) and int(value, 16) != 0


def plain(value):
    return isinstance(value, str) and bool(value.strip()) and value.isprintable()


def substantive(value):
    return (plain(value) and len(set(re.findall(r"[^\W\d_]+", value.casefold()))) >= 5
            and not UNKNOWN.search(value))


def identified(value):
    if not plain(value) or UNKNOWN.search(value):
        return False
    name = " ".join(re.findall(r"[^\W\d_]+", value.casefold()))
    return name not in {"", "author", "owner", "maintainer", "reviewer", "team", "me", "you",
                        "user", "person", "name", "example", "test", "none", "nobody", "null",
                        "someone", "anonymous", "dummy", "your team", "insert name", "xxx"}


def make_policy(pilot, design, pure=False):
    # Only an independent maintainer should perform this one-time scoping step.
    read(pilot)  # Reject duplicate fields, links and oversized configurations.
    cfg = f.policy(pilot)
    return dict(version=1, author_approval=pure, scope="pure-local" if pure else "unclassified",
                maintainer=design["reviewer"], repo=cfg["repo"], cwd=cfg["cwd"],
                inputs=cfg["files"], editable=cfg["editable"], factory_policy_sha256=f.digest(cfg),
                design_sha256=f.digest(design), **LIMITS)


def check_policy(policy, design):
    require(isinstance(policy, dict) and set(policy) == POLICY and type(policy["version"]) is int
            and policy["version"] == 1 and type(policy["author_approval"]) is bool
            and policy["scope"] in ("pure-local", "service", "sensitive", "unclassified")
            and identified(policy["maintainer"]) and f.safe(policy["repo"]) and f.safe(policy["cwd"])
            and digest_ok(policy["factory_policy_sha256"]), "Invalid review policy.")
    for key, ceiling in LIMITS.items():
        require(type(policy[key]) is int and 0 < policy[key] <= ceiling,
                "Policy limits must be positive integers within the hard ceilings.")
    for key, count in [("inputs", 40), ("editable", 5)]:
        names = policy[key]
        require(isinstance(names, list) and 1 <= len(names) <= count and all(map(f.safe, names))
                and len(set(map(str.casefold, names))) == len(names), "Unsafe or duplicated file scope.")
    require(set(policy["editable"]) <= set(policy["inputs"]), "Writable paths missing from inputs.")
    require(policy["design_sha256"] == f.digest(design), "Design changed. Get a fresh scope review.")
    require(set(design) == set(FIELDS) and len(f.encode(design)) <= 10000
            and type(design["issue"]) is int and design["issue"] > 0
            and type(design["attempts"]) is int and 1 <= design["attempts"] <= 3
            and re.fullmatch(r"src(?:\.[a-zA-Z][a-zA-Z_0-9]*){2,}", design["entrypoint"])
            and identified(design["owner"]) and identified(design["reviewer"])
            and all(plain(design[k]) and not UNKNOWN.search(design[k]) for k in
                    ("goal", "choice", "non_goals", "rollback", "staging", "entrypoint", "size", "status"))
            and isinstance(design["cases"], list) and 2 <= len(design["cases"]) <= 30
            and all(isinstance(c, dict) and set(c) == {"args", "expected"} and isinstance(c["args"], list)
                    for c in design["cases"])
            and len({f.digest(c["args"]) for c in design["cases"]}) == len(design["cases"]),
            "The design needs distinct examples, an owner, a reviewer and recovery instructions.")


def selected(root, names, sparse=False):
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), "Check source directory.")
    if sparse:
        # Refuse extra files and links instead of silently reviewing a subset of a change.
        allowed = {str(parent) for name in names for parent in Path(name).parents}
        for folder in sorted(allowed, key=lambda p: len(Path(p).parts)):
            entry = root / folder
            require(entry.is_dir() and not entry.is_symlink(), "Invalid candidate tree.")
            for path in entry.iterdir():
                key = path.relative_to(root).as_posix()
                require(not path.is_symlink() and (key in names or key in allowed),
                        "Unexpected candidate file or link. Supply only selected source files.")
    files = {}
    for name in names:
        path = root / name
        require(path.resolve().is_relative_to(root.resolve())
                and not any((root / d).is_symlink() for d in Path(name).parents),
                "A source path crosses a link.")
        files[name] = regular(path, 24000).decode("utf8")
    return files


def proof(evidence, current, policy):
    checks = evidence["checks"]
    require(isinstance(checks, list) and len(checks) == 4, "Need four check records.")
    for row, expected in zip(checks, CHECKS):
        require(isinstance(row, dict) and set(row) == {"state", "check", "exit", "output_sha256"}
                and type(row["exit"]) is int and digest_ok(row["output_sha256"])
                and (row["state"], row["check"], row["exit"]) == expected,
                "Wrong check sequence, failure, or missing check output digest.")
    require(evidence["runner"] == "docker", "Confirm the change with the isolated Docker runner.")
    verified = datetime.fromisoformat(evidence["verified_at"])
    require(verified.utcoffset() is not None and timedelta(0) <= current - verified
            <= timedelta(hours=policy["max_age_hours"]), "Stale or future-dated evidence. Repeat the checks.")


def design_proof(record, design):
    base, end = record["baseline_passed"], record["candidate_passed"]
    total = list(range(len(design["cases"])))
    require(set(record) == {"design_sha256", "baseline_passed", "candidate_passed"}
            and record["design_sha256"] == f.digest(design)
            and isinstance(base, list) and isinstance(end, list)
            and all(type(i) is int for i in base + end)
            and base == sorted(set(base)) and 0 < len(base) < len(total)
            and set(base) < set(total) and end == total,
            "Need a preserved case, a previously failing case and a pass for every design case.")
    return base


def agent_proof(run, ev, design):
    meta = ev["agent"]
    require(set(meta) - {"spec"} == {"design_sha256", "trajectory", "attempts_used", "model_calls"}
            and meta["design_sha256"] == f.digest(design) == f.digest(read(run / "design.json")),
            "The agent design or metadata changed.")
    ledger = regular(run / "trials.jsonl").decode("utf8")
    require(meta["trajectory"] == f.digest(ledger), "The agent trial history changed.")
    rows = [strict(line) for line in ledger.splitlines()]
    attempts = meta["attempts_used"]
    require(type(attempts) is int and 1 <= attempts <= design["attempts"]
            and type(meta["model_calls"]) is int and meta["model_calls"] == attempts + 2
            and len(rows) == attempts + 1 and all(type(row["attempt"]) is int and
            row["attempt"] == i for i, row in enumerate(rows)), "Incomplete agent trial history.")
    first, last = rows[0], rows[-1]
    require(first["verdict"] == "baseline" and first["source"] == ev["baseline"]
            and last["verdict"] == "keep" and last["source"] == f.digest(ev["changes"])
            and last["lost"] == [], "The chosen proposal or baseline differs from the trial record.")
    base = design_proof(dict(design_sha256=meta["design_sha256"], baseline_passed=first["passed"],
                             candidate_passed=last["passed"]), design)
    if "spec" in meta:
        spec = meta["spec"]
        require(set(spec) == {"spec_sha256", "impact_sha256", "design_sha256", "preserved_case",
                              "changed_case", "package"} and plain(spec["package"])
                and digest_ok(spec["spec_sha256"]) and digest_ok(spec["impact_sha256"])
                and spec["design_sha256"] == meta["design_sha256"]
                and type(spec["preserved_case"]) is int and spec["preserved_case"] in base
                and type(spec["changed_case"]) is int and spec["changed_case"] not in base
                and 0 <= spec["changed_case"] < len(design["cases"]),
                "The package specification conflicts with the evidence.")
    return base


def inputs(args):
    policy, design = read(args.policy), read(args.design)
    check_policy(policy, design)
    run = args.run
    require(not run.is_symlink() and run.is_dir(), "Use a protected run directory.")
    ev = read(run / "evidence.json")
    diff = regular(run / "change.diff", 32000)
    require(ev["mode"] in ("live", "local"), "Demo evidence cannot support a change decision.")
    proof(ev, datetime.now(UTC), policy)
    original = selected(args.baseline, policy["inputs"])
    require(f.digest(original) == ev["baseline"] and ev["policy"] == policy["factory_policy_sha256"],
            "The checked baseline or factory policy differs from the authorized scope.")
    common = {"mode", "checks", "diff_sha256", "baseline", "policy", "runner", "verified_at"}
    base_cases = []
    if ev["mode"] == "local":
        require(set(ev) - {"design"} == common and args.candidate,
                "Local checks need the sparse candidate directory.")
        if "design" in ev:
            base_cases = design_proof(ev["design"], design)
        proposed = selected(args.candidate, policy["editable"], sparse=True)
        changes = {n: v for n, v in proposed.items() if original[n] != v}
    else:
        require(set(ev) - {"agent"} == common | {"repo", "issue", "base", "snapshot", "changes", "reviews"}
                and ev["repo"] == policy["repo"] and type(ev["issue"]) is int
                and ev["issue"] == design["issue"] and digest_ok(ev["snapshot"])
                and re.fullmatch("[0-9a-f]{40}", ev["base"]) and int(ev["base"], 16) != 0,
                "Live evidence is incomplete or refers to a different design or repository.")
        require(isinstance(ev["reviews"], dict) and set(ev["reviews"]) == {"operations", "behavior"}
                and all(set(r) == {"pass", "reason"} and r["pass"] is True and plain(r["reason"])
                        and "simulated" not in r["reason"].casefold()
                        for r in ev["reviews"].values()), "Both live reviews must pass.")
        changes = ev["changes"]
        require(args.candidate is None, "Live evidence already contains the candidate. Omit --candidate.")
        if "agent" in ev:
            base_cases = agent_proof(run, ev, design)
    require(isinstance(changes, dict) and changes and set(changes) <= set(policy["editable"]),
            "No change or change outside the protected scope.")
    require(not any(TEST_FILE.search(n) for n in changes), "Changes to tests need a different review path.")
    rendered = f.validate(policy, {"files": original}, changes)
    require(diff == rendered.encode() and ev["diff_sha256"] == f.digest(rendered),
            "Candidate, baseline, diff and verification record do not match.")
    binding = dict(run_sha256=f.digest(ev), policy_sha256=f.digest(policy), design_sha256=f.digest(design),
                   diff_sha256=ev["diff_sha256"], baseline_sha256=ev["baseline"],
                   candidate_sha256=f.digest(changes), preserved_cases=base_cases)
    if "spec" in ev.get("agent", {}):
        binding["spec_sha256"] = ev["agent"]["spec"]["spec_sha256"]
    return policy, design, original, changes, binding


# Narrow enough to explain the inferred N/A answers. Unknown syntax goes to a peer.
PURE = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.If, ast.IfExp,
        ast.Assign, ast.Name, ast.Store, ast.Load, ast.Constant, ast.Compare, ast.Eq,
        ast.NotEq, ast.UnaryOp, ast.Not, ast.BoolOp,
        ast.And, ast.Or, ast.JoinedStr, ast.FormattedValue, ast.Call, ast.Attribute)
BRANCH = (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler,
          ast.comprehension, ast.match_case)
PROMPTS = {
    "impact": "Who or what acts on the result? Check every caller and the effect of a wrong value.",
    "scope": "Confirm ownership, scope and maintainability. Compare a simpler design and rehearse rollback in staging.",
    "spec": "Check the pinned package contracts, downstream consumers and compatibility with their owners.",
    "risk": "Trace data and permissions. Inspect privacy, access, dependencies, money and persisted state.",
    "latency": "Compare p95 and p99 under equivalent load against the service budget. Include saturation.",
    "parallel": "Prove ordering, bounded fan-out and thread safety. Test cancellation, contention and deadlock.",
    "faults": "Exercise exceptions and partial failures. Show timeouts, bounded retries, idempotency and recovery.",
    "cost": "Derive worst-case time and auxiliary space against input size. Compare a simpler alternative.",
    "examples": "Explain every new special case. Show a test at that boundary and a nearby preserved input.",
    "behavior": "Run the exact design cases. Show the original failure, preserved behavior and a counterexample.",
    "ci": "Check required CI on the exact revision. Inspect flaky checks and unrelated regressions.",
    "trust": "Have a peer verify provenance using the protected policy and original runner artifacts.",
}


def shape(source, cases):
    require("\r" not in source and source.endswith("\n"), "Use newline-terminated LF source.")
    tree = ast.parse(source)
    nodes = list(ast.walk(tree))
    complexity = 1 + sum(isinstance(n, BRANCH) for n in nodes)
    complexity += sum(len(n.values) - 1 for n in nodes if isinstance(n, ast.BoolOp))

    def depth(node):
        return int(isinstance(node, BRANCH)) + max((depth(c) for c in ast.iter_child_nodes(node)), default=0)

    # A genuine leading literal is documentation. A later expression is still unsupported.
    docs = {tree.body[0]} if ast.get_docstring(tree) is not None else set()
    body = tree.body[len(docs):]
    fn = body[0] if len(body) == 1 and isinstance(body[0], ast.FunctionDef) else None
    pure = False
    signature = None
    if fn and not fn.decorator_list and isinstance(fn.returns, ast.Name):
        args = fn.args
        signature = (fn.name, ast.dump(args), fn.returns.id)
        simple = {"str", "int", "bool"}
        types = {arg.arg: arg.annotation.id for arg in args.args if isinstance(arg.annotation, ast.Name)}
        pure = bool(types and len(types) == len(args.args) and set(types.values()) <= simple
                    and not set(types) & simple and fn.name not in simple
                    and fn.returns.id in simple and not fn.name.startswith("_")
                    and isinstance(fn.body[-1], ast.Return)
                    and not re.search(r"coding[:=]", "\n".join(source.splitlines()[:2]))
                    and all([type(v).__name__ for v in c["args"]] == list(types.values())
                            and type(c["expected"]).__name__ == fn.returns.id for c in cases)
                    and not (args.defaults or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg))
        methods = {n.func for n in nodes if isinstance(n, ast.Call)}
        annotations = {fn.returns, *(arg.annotation for arg in args.args)}
        # A single typed local, defined before use, can make a fallback easier to read.
        if ast.get_docstring(fn) is not None:
            docs.add(fn.body[0])
        first = fn.body[1] if len(fn.body) > 1 and fn.body[0] in docs else fn.body[0]
        local = None
        if (isinstance(first, ast.Assign) and len(first.targets) == 1
                and isinstance(first.targets[0], ast.Name) and first.targets[0].id not in simple | set(types)
                and all(n.id in types for n in ast.walk(first.value) if isinstance(n, ast.Name))):
            inferred = output_type(first.value, types)
            if inferred in simple:
                local = first
                types[first.targets[0].id] = inferred
        for n in nodes:
            if n in docs:
                continue
            if not isinstance(n, PURE) or isinstance(n, ast.FunctionDef) and n is not fn:
                pure = False
            if isinstance(n, ast.Name) and n.id not in types and n not in annotations:
                pure = False
            if isinstance(n, ast.Return) and output_type(n.value, types) != fn.returns.id:
                pure = False
            if isinstance(n, ast.Assign) and n is not local and not (len(n.targets) == 1
                    and isinstance(n.targets[0], ast.Name)
                    and isinstance(n.value, ast.Constant)
                    and type(n.value.value).__name__ == types.get(n.targets[0].id)):
                pure = False
            if isinstance(n, ast.Attribute) and not (n in methods and n.attr in ("strip", "isspace")
                    and isinstance(n.value, ast.Name) and types.get(n.value.id) == "str"):
                pure = False
            if isinstance(n, ast.Call) and (not isinstance(n.func, ast.Attribute) or n.args or n.keywords):
                pure = False
            if isinstance(n, ast.Constant) and type(n.value) not in (str, int, bool):
                pure = False
            if isinstance(n, ast.FormattedValue) and (n.format_spec or n.conversion != -1
                    or not isinstance(n.value, ast.Name) or types.get(n.value.id) != "str"):
                pure = False
            if isinstance(n, ast.JoinedStr) and sum(isinstance(v, ast.FormattedValue) for v in n.values) > 1:
                pure = False
    return signature, complexity, depth(tree), pure


def output_type(expr, types):
    """Infer only obvious scalar types, including branches absent from examples."""
    if isinstance(expr, ast.Name):
        return types.get(expr.id)
    if isinstance(expr, ast.Constant):
        return type(expr.value).__name__
    if isinstance(expr, ast.JoinedStr):
        return "str"
    if isinstance(expr, ast.Compare) or isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        return "bool"
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute):
        return {"strip": "str", "isspace": "bool"}.get(expr.func.attr)
    if isinstance(expr, (ast.IfExp, ast.BoolOp)):
        values = expr.values if isinstance(expr, ast.BoolOp) else [expr.body, expr.orelse]
        choices = {output_type(value, types) for value in values}
        if len(choices) == 1:
            return choices.pop()
    return None


def uncovered_comparison(before, after, cases):
    """New equality branches need a matching example for the corresponding argument."""
    def comparisons(tree):
        return {ast.dump(n): n for n in ast.walk(tree) if isinstance(n, ast.Compare)}
    tree = ast.parse(after)
    old, new = comparisons(ast.parse(before)), comparisons(tree)
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    params = [a.arg for a in functions[0].args.args] if len(functions) == 1 else []
    for key in new.keys() - old.keys():
        expr = new[key]
        if len(expr.ops) != 1 or not isinstance(expr.ops[0], (ast.Eq, ast.NotEq)):
            return True
        name, value = expr.left, expr.comparators[0]
        if isinstance(name, ast.Constant):
            name, value = value, name
        if not (isinstance(name, ast.Name) and name.id in params and isinstance(value, ast.Constant)):
            return True
        pos = params.index(name.id)
        if not any(len(c["args"]) > pos and type(c["args"][pos]) is type(value.value)
                   and c["args"][pos] == value.value for c in cases):
            return True
    return False


def analyze(policy, design, original, changes):
    """Use the actual old and new modules. Do not infer safety from diff size alone."""
    peer = set()
    metrics = dict(files=len(changes), changed_lines=0, complexity=0, nesting=0,
                   design_cases=len(design["cases"]))
    if (not policy["author_approval"] or policy["scope"] != "pure-local"
            or design["size"] != "small" or design["status"] != "approved"
            or design["unresolved"] != [] or design["one_way_changes"] != []
            or len(changes) != 1 or len(policy["editable"]) != 1
            or identity(design["owner"]) in {
                identity(design["reviewer"]), identity(policy["maintainer"])}):
        peer.add("scope")
    if policy["scope"] != "pure-local":
        peer.update(("risk", "latency", "parallel", "faults"))
    if sensitive(policy["repo"]) or any(sensitive(design[k]) for k in
            ("goal", "choice", "non_goals", "entrypoint", "rollback", "staging")):
        peer.add("risk")
    module, _, func = design["entrypoint"].rpartition(".")
    path = policy["cwd"] + "/" + module.replace(".", "/") + ".py"
    if not module.startswith("src.") or set(changes) != {path}:
        peer.add("scope")
    for name, after in changes.items():
        before = original[name]
        if sensitive(name) or sensitive(after) or sensitive(before):
            peer.add("risk")
        for op, a, b, c, d in difflib.SequenceMatcher(
                None, before.splitlines(), after.splitlines()).get_opcodes():
            if op != "equal":
                metrics["changed_lines"] += b - a + d - c
        if not name.endswith(".py"):
            peer.update(("scope", "risk", "latency", "parallel", "faults"))
            continue
        old = shape(before, design["cases"])
        new = shape(after, design["cases"])
        if uncovered_comparison(before, after, design["cases"]):
            peer.add("examples")
        metrics["complexity"] = max(metrics["complexity"], old[1], new[1])
        metrics["nesting"] = max(metrics["nesting"], old[2], new[2])
        if old[0] != new[0] or not new[0] or new[0][0] != func:
            peer.add("scope")
        if not new[0] or new[0][2] != "str":
            peer.add("impact")
        if not old[3] or not new[3]:
            peer.update(("risk", "latency", "parallel", "faults"))
        if any(len(text.splitlines()) > 60 or any(len(line) > 160 for line in text.splitlines())
               for text in (before, after)):
            peer.add("scope")
    if any(metrics[k] > policy["max_" + k] for k in ("complexity", "nesting", "changed_lines")):
        peer.add("cost")
    return metrics, peer


def route(material, assessment, trusted_policy=None, trusted_run=None):
    policy, design, original, changes, binding = material
    require(isinstance(assessment, dict) and set(assessment) == {"version", "binding", "answers"}
            and type(assessment["version"]) is int
            and assessment["version"] == 1 and f.digest(binding) == f.digest(assessment["binding"]),
            "Assessment is incomplete or bound to another run, policy or design.")
    a = assessment["answers"]
    require(isinstance(a, dict) and set(a) == set(ANSWERS) and all(isinstance(v, str) for v in a.values()),
            "Use the generated assessment fields.")
    require(a["behavior"] in {"verified", "regressed", "unknown"}
            and a["ci"] in {"passed", "pre-pr", "failed", "unknown"}
            and a["risk"] in {"display-only", "pure-local", "decision", "service", "sensitive", "unknown"}, "Unknown answer code.")
    require(a["behavior"] != "regressed", "Behavior regression reported. Fix it and repeat verification.")
    require(a["ci"] != "failed", "CI failed. Repair the change before reconsidering.")
    metrics, peer = analyze(policy, design, original, changes)
    if not binding.get("preserved_cases"):
        peer.add("behavior")
    if "spec_sha256" in binding:
        peer.add("spec")
    for pin, key in ((trusted_policy, "policy_sha256"), (trusted_run, "run_sha256")):
        if pin is None:
            peer.add("trust")
        else:
            require(pin == binding[key], "Trusted record hash mismatch. Stop and inspect provenance.")
    if (a["behavior"] != "verified" or not substantive(a["contract"])
            or re.search(r"\b(?:not|never|didn.t)\s+(?:run|check|test|verify|exercise)\b", a["contract"], re.I)):
        peer.add("behavior")
    if (not substantive(a["alternative"]) or len({identity(a[k]) for k in
            ("contract", "alternative", "complexity")}) != 3
            or re.search(r"\b(?:not|never|didn.t)\s+(?:consider|compare|evaluate)\b", a["alternative"], re.I)):
        peer.add("scope")
    # Purity says nothing about the cost of returning the wrong value. A
    # declaration about downstream use is independent of the code's shape.
    if a["risk"] != "display-only":
        peer.add("impact")
    if a["risk"] in ("sensitive", "decision", "unknown"):
        peer.add("risk")
    if a["risk"] in ("service", "unknown"):
        peer.update(("risk", "latency", "parallel", "faults"))
    if (a["ci"] == "unknown" or a["ci"] == "passed"
            and not re.fullmatch(r"(?!0{40})[0-9a-f]{40} (?:run|build|job) [1-9][0-9]{0,19}", a["ci_evidence"])
            or a["ci"] == "pre-pr" and a["ci_evidence"]):
        peer.add("ci")
    cost = a["complexity"]
    if any(sensitive(a[k]) for k in ("contract", "alternative", "complexity")):
        peer.add("risk")
    if (len(re.findall(r"\bO\(\s*1\s*\)", cost)) == 2 and any(
            isinstance(node, ast.FormattedValue)
            or (isinstance(node, ast.Attribute) and node.attr in ("strip", "isspace"))
            for name, source in changes.items() if name.endswith(".py") for node in ast.walk(ast.parse(source)))):
        peer.add("cost")
    if (not substantive(cost) or len(re.findall(r"\bO\s*\(", cost)) != 2
            or len(re.findall(r"\bO\(\s*(?:1|n)\s*\)", cost)) != 2
            or not re.search(r"\btime\b", cost, re.I) or not re.search(r"\b(space|memory)\b", cost, re.I)):
        peer.add("cost")
    return dict(decision="PEER_REVIEW" if peer else "AUTHOR_ELIGIBLE", human_decision_required=True,
                metrics=metrics, topics=sorted(peer), questions=[PROMPTS[k] for k in sorted(peer)],
                binding=binding, assessment_sha256=f.digest(assessment),
                ci=a["ci"], note="Advisory only. No approval issued. CI is human-reported. Repository rules still apply.")


def template(binding):
    return dict(version=1, binding=binding, answers=ANSWERS.copy())


def demo():
    """No persisted or publishable credentials, receipts or approvals."""
    d = read(ROOT / "examples/design.json")
    p = make_policy(ROOT / "pilot.json", d, True)
    answers = read(ROOT / "examples/review/answers.json")
    before = {f.SAMPLE: 'def greet(name: str) -> str:\n    return f"Hello, {name}!"\n'}
    rows = []
    for label, code, behavior in [
        ("Bounded text fallback", f.FIX, "verified"),
        ("New dependency", "import logging\n" + f.FIX, "verified"),
        ("Trimmed a valid name", f.FIX.replace("{name}", "{name.strip()}"), "regressed"),
    ]:
        changes = {f.SAMPLE: code}
        binding = dict(policy_sha256=f.digest(p), run_sha256=f.digest(["simulation", code]),
                       preserved_cases=[0, 3])
        assessment = dict(version=1, binding=binding, answers=answers | {"behavior": behavior})
        try:
            report = route((p, d, before, changes, binding), assessment,
                           binding["policy_sha256"], binding["run_sha256"])
            rows.append(dict(scenario=label, decision=report["decision"], topics=report["topics"]))
        except Block as err:
            rows.append(dict(scenario=label, decision="BLOCK", reason=str(err)))
    return dict(simulated=True, scenarios=rows, note="Synthetic routing only. No human decision or CI simulated as real.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("demo", help="Three synthetic decisions without writing files")
    policy = sub.add_parser("policy", help="Maintainer prepares an independently controlled scope", allow_abbrev=False)
    policy.add_argument("--pilot", type=Path, required=True)
    policy.add_argument("--design", type=Path, required=True)
    policy.add_argument("--pure-local", action="store_true", help="Independent maintainer reviewed all callers and confirmed a reversible, isolated local scope")
    policy.add_argument("--out", required=True, type=Path)
    for mode in ("template", "check"):
        cmd = sub.add_parser(mode, allow_abbrev=False)
        cmd.add_argument("run", type=Path)
        for key in ("policy", "design", "baseline", "candidate"):
            cmd.add_argument("--" + key, type=Path, required=key != "candidate")
        if mode == "template":
            cmd.add_argument("--out", type=Path, required=True)
        else:
            cmd.add_argument("--assessment", type=Path, required=True)
            cmd.add_argument("--trust-policy", help="SHA-256 from the independent maintainer")
            cmd.add_argument("--trust-run", help="SHA-256 captured directly from trusted verification")
            cmd.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.mode == "demo":
            print(json.dumps(demo(), indent=2))
            return 0
        if args.mode == "policy":
            spec = read(args.design)
            policy = make_policy(args.pilot, spec, args.pure_local)
            check_policy(policy, spec)
            save(args.out, policy)
            print("Scope SHA-256", f.digest(policy))
            return 0
        material = inputs(args)
        if args.mode == "template":
            save(args.out, template(material[-1]))
            print("Record preserved and changed cases, the simpler alternative and time/space cost.")
            print("Set behavior, risk and CI state. What relies on this output if it is wrong? See docs/review.md.")
            return 0
        result = route(material, read(args.assessment), args.trust_policy, args.trust_run)
    except (Block, OSError, ValueError, SyntaxError, TypeError, KeyError, IndexError, AttributeError,
            RecursionError, OverflowError, f.Stop) as err:
        message = str(err) if isinstance(err, Block) else "Invalid or missing input. Check syntax, hashes and paths."
        result = dict(decision="BLOCK", human_decision_required=True, questions=[message],
                      note="Stop and resolve the evidence gap.")
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2))
    else:
        print(result["decision"], "•", result["note"])
        if "metrics" in result:
            m = result["metrics"]
            print(f"{m['files']} file(s) • {m['changed_lines']} changed lines • complexity {m['complexity']}"
                  f" • nesting {m['nesting']} • {m['design_cases']} design cases • CI {result['ci']}")
        for prompt in result["questions"]:
            print("-", prompt)
    return EXIT[result["decision"]]


if __name__ == "__main__":
    sys.exit(main())
