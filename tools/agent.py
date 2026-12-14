"""Design-gated implementation loop for small, deterministic Python functions."""
import argparse
import json
import re
import sys
import uuid
import unicodedata
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import factory as f
from tools.release import unique_fields

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples/design.json"
FIELDS = ("issue status size owner reviewer goal non_goals choice rollback staging one_way_changes "
          "unresolved attempts entrypoint cases").split()


def identity(label):
    """Compare human labels conservatively. This does not authenticate the people."""
    return " ".join(unicodedata.normalize("NFKC", label).casefold().split())


def design(path, cfg):
    f.require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 10000,
              "Use a small regular design file of up to 10,000 bytes")
    d = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique_fields)
    return validate_design(d, cfg)


def validate_design(d, cfg=None):
    f.require(isinstance(d, dict) and set(d) == set(FIELDS), "Use the design template fields")
    f.require(type(d["issue"]) is int and d["issue"] > 0, "Check issue number")
    f.require(d["size"] == "small" and d["status"] == "approved", "Split and approve a reversible slice")
    f.require(d["one_way_changes"] == [] and d["unresolved"] == [],
              "Resolve open decisions and route irreversible work to a human")
    for key in ("owner", "reviewer", "goal", "non_goals", "choice", "staging", "rollback"):
        value = d[key]
        f.require(isinstance(value, str) and value.strip() and value.isprintable()
                  and value.strip().casefold().rstrip(".?!") not in
                  {"", "-", "tbd", "todo", "unknown", "pending", "n/a", "none", "unassigned",
                   "placeholder", "to be determined", "to be confirmed"}, "Check " + key)
    f.require(identity(d["owner"]) != identity(d["reviewer"]), "Name a separate reviewer")
    f.require(type(d["attempts"]) is int and 1 <= d["attempts"] <= 3, "Use 1 to 3 attempts")
    entry = d["entrypoint"]
    f.require(isinstance(entry, str) and re.fullmatch(r"src(?:\.[a-zA-Z][a-zA-Z_0-9]*){2,}", entry),
              "Use src.module.function")
    if cfg is not None:
        source = cfg["cwd"] + "/" + entry.rsplit(".", 1)[0].replace(".", "/") + ".py"
        f.require(cfg["editable"] == [source], "Design must match the single editable module")
    cases = d["cases"]
    f.require(isinstance(cases, list) and 2 <= len(cases) <= 30, "Supply 2 to 30 development examples")
    args = set()
    for case in cases:
        f.require(isinstance(case, dict) and set(case) == {"args", "expected"} and isinstance(case["args"], list),
                  "Each case needs positional args and expected JSON")
        args.add(f.digest(case["args"]))
    f.require(len(args) == len(cases), "Examples must have distinct inputs")
    f.require(len(f.encode(d)) <= 10000, "Split the design into smaller changes")
    return d


def probe(d):
    validate_design(d)
    # Only approved JSON arguments enter the runner. No commands from the issue.
    module, func = d["entrypoint"].rsplit(".", 1)
    return f"""from {module} import {func} as target
import json
examples = json.loads({json.dumps(d["cases"])!r})
passed = []
for idx, case in enumerate(examples):
    try:
        result = json.dumps(target(*case['args']), sort_keys=True, allow_nan=False)
        if result == json.dumps(case['expected'], sort_keys=True, allow_nan=False):
            passed.append(idx)
    except Exception:
        pass
print(json.dumps(passed))
"""


def score(cfg, files, d, host=False):
    screen = dict(cfg, probe=probe(d), acceptance=["python", "-B", "_acceptance.py"])
    code, output = f.run_check(screen, files, "acceptance", host)
    if code == 1:
        return None
    f.require(code == 0, "Development runner failed")
    try:
        passed = json.loads(output)
    except ValueError:
        raise f.Stop("Unexpected development output") from None
    f.require(isinstance(passed, list) and all(type(x) is int and 0 <= x < len(d["cases"]) for x in passed)
              and len(set(passed)) == len(passed), "Invalid development score")
    return set(passed)


def simulate(i):
    # Three competing trusted implementations for the same public example.
    return {f.SAMPLE: [
        f.FIX.replace("if not name.strip()", "if not name"),
        f.FIX.replace("{name}", "{name.strip()}"),
        f.FIX,
    ][i]}


def log(folder, record):
    with (folder / "trials.jsonl").open("ab") as stream:
        stream.write(f.encode(record) + b"\n")


def experiment(cfg, snap, d, folder, demo=False, host=False, binding=None):
    f.require(not host or demo, "Live code requires isolation")
    validate_design(d, cfg)
    if binding is not None:
        f.require("kind" not in binding and binding.get("design_sha256") == f.digest(d),
                  "Only a binding for this Python design can start a build")
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    f.write(folder / "design.json", d)
    expected = set(range(len(d["cases"])))
    best = score(cfg, snap["files"], d, host)
    f.require(best is not None and 0 < len(best) < len(expected),
              "Need a passing invariant and a missing behavior on the base")
    if binding is not None:
        f.require(binding["preserved_case"] in best and binding["changed_case"] not in best,
                  "Baseline contradicts the preserved or changed example. Discuss it before building.")
    log(folder, dict(attempt=0, verdict="baseline", passed=sorted(best), source=f.digest(snap["files"])))
    incumbent = {}
    seen = set()
    previous = None
    brief = {k: d[k] for k in ("goal", "non_goals", "choice", "entrypoint", "cases")}
    for i in range(d["attempts"]):
        feedback = {"design": brief, "passed": sorted(best), "missing": sorted(expected - best),
                    "last_attempt": previous}
        current = dict(snap, files=snap["files"] | incumbent,
                       body=snap["body"] + "\nApproved examples and current feedback\n" + f.encode(feedback).decode())
        candidate = simulate(i) if demo else f.build(cfg, current)
        diff = f.validate(cfg, snap, candidate)
        fingerprint = f.digest(candidate)
        if fingerprint in seen:
            log(folder, dict(attempt=i+1, verdict="repeat", source=fingerprint))
            raise f.Stop("Repeated proposal. Revisit the design.")
        seen.add(fingerprint)
        (folder / f"attempt-{i+1}.diff").write_bytes(diff.encode())
        passed = score(cfg, snap["files"] | candidate, d, host)
        verdict = "crash" if passed is None else ("keep" if passed > best else "discard")
        previous = dict(verdict=verdict, passed=sorted(passed or set()),
                        lost=sorted(best - (passed or set())))
        log(folder, dict(attempt=i+1, source=fingerprint, **previous))
        if verdict == "keep":
            best, incumbent = passed, candidate
        if best == expected:
            break
    f.require(best == expected, "Development budget exhausted. No eligible candidate.")
    # No adaptive retries on the independent check or either review.
    context = dict(design_sha256=f.digest(d), attempts_used=i+1,
                   model_calls=0 if demo else i+3, trajectory=f.digest((folder / "trials.jsonl").read_text()))
    if binding is not None:
        context["spec"] = binding
    return f.assemble(cfg, snap, incumbent, folder, demo, host, reserved=True, agent=context,
                      review_brief=brief)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    demo = sub.add_parser("demo")
    demo.add_argument("--out", type=Path)
    demo.add_argument("--docker", action="store_true")
    for mode in ("plan", "run"):
        cmd = sub.add_parser(mode)
        cmd.add_argument("design", type=Path)
        cmd.add_argument("--policy", type=Path, required=True)
        cmd.add_argument("--spec", type=Path, help="Optional reviewed cross-package spec")
        cmd.add_argument("--catalog", type=Path, help="Pinned root catalog for --spec")
        if mode == "run":
            cmd.add_argument("--approve", required=True)
            cmd.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.mode == "demo":
        cfg = f.policy(ROOT / "pilot.json")
        d = design(DEMO, cfg)
        out = args.out or Path("runs") / ("agent-" + uuid.uuid4().hex[:8])
        files = {name: (ROOT / name).read_text(encoding="utf8") for name in cfg["files"]}
        files[f.SAMPLE] = 'def greet(name: str) -> str:\n    return f"Hello, {name}!"\n'
        snap = dict(base="example", number=1, files=files, body=f.EXAMPLE)
        experiment(cfg, snap, d, out, demo=True, host=not args.docker)
        print("Scripted proposals and reviews • real checks • no publication")
        print((out / "trials.jsonl").read_text(), out)
        return
    cfg = f.policy(args.policy)
    d = design(args.design, cfg)
    if args.spec or args.catalog:
        from tools import spec
        spec.runner_document(args.spec, args.catalog, d)
    snap = f.snapshot(cfg, d["issue"])
    plan = {"design": d, "snapshot": snap, "max_calls": d["attempts"] + 2}
    if args.spec or args.catalog:
        from tools import spec
        plan["spec"] = spec.guard(args.spec, args.catalog, d, cfg, snap["base"])
    if args.mode == "plan":
        print(json.dumps(plan, indent=2))
        print("Builder", cfg["builder"], "Reviewer", cfg["reviewer"])
        print("Review policy and design. Plan SHA-256", f.digest(plan))
        return
    f.require(f.digest(plan) == args.approve, "Plan, policy, design or source changed")
    f.require(not args.out.exists(), "Choose a new directory")
    f.verify(cfg, snap, {}, base_only=True)
    with Usage(args.out):
        result = experiment(cfg, snap, d, args.out, binding=plan.get("spec"))
    print("Review all evidence in", args.out)
    print("Draft approval SHA-256", f.digest(result))


class Usage:
    """Create an owner-only usage log after the experiment reserves a new directory."""
    def __init__(self, out):
        self.out = out
        self.stream = None

    def write(self, data):
        if self.stream is None:
            self.stream = (self.out / "usage.jsonl").open("xb")
            (self.out / "usage.jsonl").chmod(0o600)
        return self.stream.write(data)

    def flush(self):
        self.stream.flush()

    def __enter__(self):
        self.token = f.USAGE.set(self)

    def __exit__(self, *exc):
        f.USAGE.reset(self.token)
        if self.stream:
            self.stream.close()


if __name__ == "__main__":
    try:
        main()
    except (f.Stop, OSError, ValueError, TypeError, KeyError, f.subprocess.SubprocessError) as exc:
        sys.exit("STOP " + ascii(str(exc)))
