"""Optional preflight for a change to shared behavior. No provider or remote calls."""
import argparse
import json
from pathlib import Path
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import agent
from tools import catalog
import factory
from tools.release import unique_fields

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples/spec/greeter.json"
DESIGN = ROOT / "examples/design.json"
HUMAN_DESIGN = ROOT / "examples/spec/welcome-behavior.json"
HUMAN_SAMPLE = ROOT / "examples/spec/welcome-handoff.json"
HUMAN_FIELDS = (set(agent.FIELDS) - {"issue", "attempts"}) | {"kind"}
CATALOG = ROOT / "examples/catalog/catalog.json"
QUESTIONS = {
    "problem": "Who experienced the problem and what happened? Give one observed example.",
    "outcome": "Which measure, baseline, target and observation window would change the decision?",
    "alternative": "What is the cheapest reversible alternative? Why would it be insufficient?",
    "stop": "What observed result would stop the rollout and trigger recovery?",
}
ROLES = {"builder": "Work only on the approved module and public examples.",
         "consumer": "Check a direct caller and one downstream journey against the contract.",
         "reviewer": "Challenge the preserved case, alternative and failure behavior independently."}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path, limit=65536):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= limit,
            f"Use a reviewed regular JSON file of at most {limit} bytes")
    data = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique_fields)
    require(isinstance(data, dict), "Expected a JSON object")
    factory.encode(data)
    return data


def answered(text):
    return (isinstance(text, str) and 0 < len(text) <= 1000 and text.isprintable() and
            text.strip().casefold() not in {"", "-", "?", "tbd", "todo", "unknown", "n/a", "none"})


def selected(loaded, package):
    """Bind only this change's dependency neighborhood, including direct edges."""
    require(isinstance(package, str), "Expected a package ID")
    impact = catalog.impact_of(loaded, package)
    ids = {package, *(r["id"] for k in ("consumers", "dependencies") for r in impact[k])}
    relevant = {k: v for k, v in impact.items() if k not in {"catalog_sha256", "warnings", "cycles"}}
    relevant["edges"] = {r["id"]: r["depends_on"] for r in loaded["packages"] if r["id"] in ids}
    relevant["cycles"] = [c for c in loaded["cycles"] if ids.intersection(c)]
    return relevant


def handoff(design):
    """Process a language-neutral label as data. Never turn it into an executable entry point."""
    if "kind" not in design:
        return False
    require(design["kind"] == "human" and set(design) == HUMAN_FIELDS
            and design["status"] in ("draft", "reviewed") and len(factory.encode(design)) <= 10_000,
            "Use the human behavior template without issue, attempts or automation fields")
    return True


def template(loaded, package, design):
    scope = selected(loaded, package)
    direct = [r for r in scope["consumers"] if r["distance"] == 1]
    cases = design["cases"]
    require(isinstance(cases, list) and 2 <= len(cases) <= 30, "Use a design with two to thirty examples")
    marker = {"kind": "human"} if handoff(design) else {}
    return dict(**marker, schema=1, package=package, design_sha256=factory.digest(design),
                impact_sha256=factory.digest(scope), **dict.fromkeys(QUESTIONS, ""),
                compatibility="unknown", preserved_case=None, changed_case=None,
                consumer_checks={r["id"]: "" for r in direct}, open_questions=[], reviewed_by="")


def review(spec, design, loaded):
    """Return one ordered queue of questions. It is never an approval."""
    expected = template(loaded, spec["package"], design)
    scope = selected(loaded, spec["package"])
    human = handoff(design)
    require(type(spec.get("schema")) is int and spec["schema"] == 1 and set(spec) == set(expected)
            and spec.get("kind") == expected.get("kind"), "Start from a matching current spec template")
    require(isinstance(spec["consumer_checks"], dict) and isinstance(spec["open_questions"], list)
            and all(answered(s) for s in spec["open_questions"]), "Check the consumer and question fields")
    questions = []
    if spec["design_sha256"] != expected["design_sha256"]:
        questions.append("Design changed. Compare the examples and prepare a fresh review.")
    if spec["impact_sha256"] != expected["impact_sha256"]:
        questions.append("Affected packages changed. Recheck ownership, pinned revisions and consumers.")
    for field, question in QUESTIONS.items():
        if not answered(spec[field]):
            questions.append(question)
    if spec["compatibility"] not in ("internal", "backward-compatible"):
        questions.append("Can existing callers keep working? Split a breaking change into compatible steps first.")
    if design.get("size") != "small" or design.get("one_way_changes") != []:
        questions.append("Which reversible slice can be tested without changing persistent data or permissions?")
    if design.get("unresolved") != [] or spec["open_questions"]:
        questions.append("Resolve the recorded open decisions with their owners before implementation.")
    for key in ("goal", "non_goals", "choice", "rollback", "staging", "owner", "reviewer", "entrypoint"):
        if not answered(design.get(key)):
            questions.append(f"Which person can settle the design field {key}?")
    cases = design["cases"]
    require(all(isinstance(c, dict) and set(c) == {"args", "expected"} and isinstance(c["args"], list)
                for c in cases), "Use positional design examples with expected results")
    if len({factory.digest(c["args"]) for c in cases}) != len(cases):
        questions.append("Which expected result is authoritative for the repeated input?")
    keep, change = spec["preserved_case"], spec["changed_case"]
    if not (all(type(index) is int and 0 <= index < len(cases) for index in (keep, change)) and keep != change):
        questions.append("Which two different case indices prove preserved and changed behavior? Count from zero.")
    if not answered(scope["owner"]) or scope["owner"].casefold() == "unassigned":
        questions.append("Who owns the selected package? Confirm the discovery draft before relying on it.")
    if not scope["test"] or not scope["contract"]:
        questions.append("Where are the selected package's contract and test? Record paths in the catalog.")
    if scope["cycles"]:
        questions.append("Which owner can verify the affected dependency cycle as one release? Use human review.")
    direct_ids = set(expected["consumer_checks"])
    for peer in scope["consumers"]:
        if peer["distance"] != 1:
            continue
        if peer["owner"].casefold() == "unassigned":
            questions.append(f"Who is responsible for {peer['id']}?")
        if not answered(spec["consumer_checks"].get(peer["id"])):
            questions.append(f"What compatibility check will {peer['id']} use at its boundary?")
    if set(spec["consumer_checks"]) - direct_ids:
        questions.append("Remove stale consumer references after inspecting the current graph.")
    reviewer = spec["reviewed_by"]
    status = "reviewed" if human else "approved"
    if not (answered(reviewer) and design.get("status") == status and reviewer == design.get("reviewer")
            and agent.identity(reviewer) != agent.identity(str(design.get("owner")))):
        questions.append("Has a distinct human reviewer accepted this design and the recorded answers?")
    if not questions and not human:
        try:
            agent.validate_design(design)
        except factory.Stop as exc:
            questions.append(str(exc))
    brief = {k: design[k] for k in ("goal", "non_goals", "choice", "entrypoint") if k in design}
    if not questions:
        brief["preserved"] = cases[keep]
        brief["changed"] = cases[change]
    context = {k: scope[k] for k in ("package", "repo", "revision", "root", "contract", "test")}
    for direction in ("dependencies", "consumers"):
        peers = scope[direction]
        context[direction] = [{k: r[k] for k in ("id", "distance", "contract", "test")} for r in peers[:12]]
        context[direction + "_omitted"] = max(0, len(peers) - 12)
    marker = {"kind": "human"} if human else {}
    roles = ROLES if not human else {
        "implementer": "A person verifies the behavior with the project's normal tests. No factory writer.",
        "consumer": ROLES["consumer"], "reviewer": ROLES["reviewer"]}
    context.update(**marker, role_map=roles, design=brief)
    if any(context[k + "_omitted"] for k in ("consumers", "dependencies")):
        questions.append("This change exceeds the small context limit. Split the scope or use a human-led review.")
    if len(packet(dict(context, synthetic=False))) > 16384:
        questions.append("The context packet exceeds 16 KiB. Reduce examples or inspect the boundary manually.")
    binding = dict(spec_sha256=factory.digest(spec), impact_sha256=expected["impact_sha256"],
                   design_sha256=expected["design_sha256"], preserved_case=keep, changed_case=change,
                   package=spec["package"])
    ready = "READY_FOR_HANDOFF" if human else "READY_FOR_PLAN"
    return dict(**marker, decision="DISCUSS" if questions else ready, questions=questions,
                catalog_sha256=loaded["catalog_sha256"], binding=binding,
                context=context if not questions else None)


def runner_document(spec_file, catalog_file, design):
    """Catch mixed human and executable documents before an issue lookup."""
    require(spec_file and catalog_file, "Supply both --spec and --catalog")
    document = read(spec_file)
    require("kind" not in document and "kind" not in design,
            "A human handoff cannot authorize a Python build, verification or draft")
    return document


def guard(spec_file, catalog_file, design, cfg, base):
    """Reconstruct the binding at planning, execution and draft creation."""
    document = runner_document(spec_file, catalog_file, design)
    loaded = catalog.load(catalog_file)
    findings = review(document, design, loaded)
    require(not findings["questions"], "Review blocked. " + " ".join(findings["questions"][:2]))
    agent.validate_design(design, cfg)
    for path in cfg["editable"]:
        mapped = catalog.locate_of(loaded, cfg["repo"], path)
        require(mapped["package"] == document["package"], "Editable path outside the reviewed package")
        require(mapped["revision"] == base, "Catalog revision differs from the actual base. Refresh and review.")
    return findings["binding"]


def packet(obj):
    return json.dumps(obj, allow_nan=False, ensure_ascii=True, indent=2).encode() + b"\n"


def save(path, obj):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as out:
        path.chmod(0o600)
        out.write(packet(obj))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("demo", "init", "grill", "check"):
        cmd = sub.add_parser(name)
        if name != "demo":
            cmd.add_argument("--design", type=Path, required=True)
            cmd.add_argument("--catalog", type=Path, required=True)
        if name == "init":
            cmd.add_argument("--package", required=True)
        elif name != "demo":
            cmd.add_argument("spec", type=Path)
        if name == "grill":
            cmd.add_argument("--all", action="store_true", help="Print every unresolved question")
        else:
            cmd.add_argument("--out", type=Path, required=name == "init")
    args = parser.parse_args(argv)
    demo = args.action == "demo"
    design = read(DESIGN if demo else args.design, 10000)
    loaded = catalog.load(CATALOG if demo else args.catalog)
    if args.action == "init":
        save(args.out, template(loaded, args.package, design))
        print("Unapproved template", args.out)
        return 0
    document = read(SAMPLE if demo else args.spec)
    if demo:
        before = review(template(loaded, document["package"], design), design, loaded)
        print("Synthetic exercise. First question →", before["questions"][0])
    result = review(document, design, loaded)
    questions = result["questions"]
    if args.action == "grill":
        for q in questions if args.all else questions[:1]:
            print(q)
        if not questions:
            print("No unresolved structural question. Confirm the actual evidence with the reviewer.")
        return 0
    print(result["decision"])
    for q in questions:
        print("•", q)
    if args.out:
        args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
        context = result.pop("context")
        synthetic = (demo or document == read(SAMPLE) or design == read(DESIGN)
                     or document == read(HUMAN_SAMPLE) or design == read(HUMAN_DESIGN)
                     or loaded["catalog_sha256"] == catalog.load(CATALOG)["catalog_sha256"])
        save(args.out / "decision.json", dict(result, synthetic=synthetic))
        if context:
            save(args.out / "context.json", dict(context, synthetic=synthetic))
            print("Inspect scoped context at", args.out / "context.json")
    return int(bool(questions))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (factory.Stop, ValueError, OSError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
        sys.exit("Spec check stopped. " + ascii(str(exc)))
