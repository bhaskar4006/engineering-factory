"""Prepare peer questions from two committed Git trees. No tests or approval."""
import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime
import json
from pathlib import Path
import re
import subprocess
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import catalog
from tools.discover import checkout, git, require, SHA, write

MAX_PATHS = 2000
MAX_BYTES = 2 * 1024 * 1024
MODE = rb"(000000|100644|100755|120000|160000)"
HEADER = re.compile(rb":" + MODE + b" " + MODE + rb" [0-9a-f]{40} [0-9a-f]{40} ([ADMT])")


def parse(raw):
    """Read --raw -z records. Keep even paths outside the catalog alphabet."""
    require(raw.count(b"\x00") <= MAX_PATHS * 2, "Over 2,000 changed paths. Review smaller slices.")
    fields = raw.split(b"\x00")
    require(fields.pop() == b"" and len(fields) % 2 == 0, "Incomplete Git path list")
    rows = {}
    for index in range(0, len(fields), 2):
        header = HEADER.fullmatch(fields[index])
        path = fields[index + 1].decode("utf8", errors="surrogateescape")
        require(header and path and path not in rows, "Unexpected Git path record")
        old, new, status = (field.decode("ascii") for field in header.groups())
        require((status == "A") == (old == "000000") and (status == "D") == (new == "000000"),
                "Inconsistent Git path record")
        rows[path] = dict(status=status, before=old, after=new)
    return rows


def current(root):
    return git(root, "rev-parse", "--verify", "HEAD").strip().decode("ascii")


def diff(root, base, head):
    require(SHA.fullmatch(head) and git(root, "cat-file", "-t", head).strip() == b"commit",
            "Use HEAD or a full 40-digit head commit")
    try:
        anchors = git(root, "merge-base", "--all", base, head).splitlines()
    except ValueError:
        raise ValueError("Cannot establish shared ancestry. Check local history and commit IDs.") from None
    require(anchors == [base.encode("ascii")],
            "Base is not the unique common ancestor. Confirm the intended branch point and retry.")
    raw = git(root, "diff-tree", "-r", "--raw", "-z", "--no-commit-id", "--no-renames",
              "--no-ext-diff", "--no-textconv", "--no-color", "--no-abbrev", "-O/dev/null",
              "--ignore-submodules=none", base, head, "--", limit=MAX_BYTES)
    return parse(raw)


def trace(rows, graph, name, base):
    """Match root ownership and explicitly shared contract/test files, then walk callers once."""
    unknown = dict(unmapped=None, packages=[], callers=None, cycle=False, coedited=[])
    if graph is None:
        return dict(coverage="absent", **unknown)
    repo = next((r for r in graph["repositories"] if r["repo"].lower() == name.lower()), None)
    require(repo, "Repository name absent from catalog. Check --name and --catalog.")
    if repo["revision"] != base:
        return dict(coverage="stale", **unknown)
    packages = {p["id"]: p for p in graph["packages"]}
    roots, references = {}, defaultdict(set)
    for key, p in packages.items():
        if p["repo"] == repo["repo"]:
            roots[p["root"]] = key
            for field in ("contract", "test"):
                if field in p:
                    references[p[field]].add(key)
    touched = set()
    unmapped = 0
    for path, item in rows.items():
        ids = references.get(path, set()).copy()
        if catalog.relative(path):
            root = path
            while root and root not in roots:
                root = root.rpartition("/")[0]
            if root or "." in roots:
                ids.add(roots[root or "."])
        item["packages"] = sorted(ids)
        unmapped += int(not ids)
        touched.update(ids)

    # A virtual root reaches all changed packages in one step, even through cycles.
    _, reverse = catalog.graphs(packages.values())
    hops = catalog.distance({**reverse, "": sorted(touched)}, "")
    coedited = {peer for key in touched for peer in reverse[key] if peer in touched}
    callers = [dict(id=k, owner=packages[k]["owner"], repo=packages[k]["repo"], distance=hops[k] - 1)
               for k in sorted(hops, key=lambda p: (hops[p], p)) if k not in touched]
    return dict(coverage="partial" if unmapped else "mapped", unmapped=unmapped,
                packages=[dict(id=k, owner=packages[k]["owner"]) for k in sorted(touched)],
                callers=callers if touched else None, coedited=sorted(coedited),
                cycle=any(set(group).intersection(hops) for group in graph["cycles"]))


def link(path, graph, scope):
    """Match only the package neighborhood in a tools/spec.py decision, never the implementation."""
    if not path:
        return "absent"
    from tools import spec

    try:
        doc = spec.read(Path(path))
        binding = doc["binding"]
        human = doc.get("kind") == "human"
        fields = {"decision", "synthetic", "questions", "catalog_sha256", "binding"}
        require(set(doc) == fields.union({"kind"} if human else set())
                and doc["synthetic"] is False and isinstance(doc["questions"], list)
                and isinstance(binding, dict)
                and set(binding) == {"impact_sha256", "design_sha256", "spec_sha256", "package",
                                     "preserved_case", "changed_case"}
                and isinstance(binding["package"], str) and catalog.ID.fullmatch(binding["package"])
                and all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v)
                        for v in [doc["catalog_sha256"], binding["impact_sha256"],
                                  binding["design_sha256"], binding["spec_sha256"]]), "Invalid decision")
        discuss = doc["decision"] == "DISCUSS" and bool(doc["questions"])
        cases = [binding["preserved_case"], binding["changed_case"]]
        required = "READY_FOR_HANDOFF" if human else "READY_FOR_PLAN"
        require(discuss or (doc["decision"] == required and not doc["questions"]
                and all(type(c) is int and 0 <= c < 30 for c in cases) and cases[0] != cases[1]),
                "Invalid decision")
    except (ValueError, KeyError, TypeError, OSError, RecursionError):
        raise ValueError("Expected a real tools/spec.py decision.json. Check the file and synthetic flag.") from None
    package = binding["package"]
    if (scope["coverage"] != "mapped" or [p["id"] for p in scope["packages"]] != [package]
            or spec.factory.digest(spec.selected(graph, package)) != binding["impact_sha256"]):
        return "stale"
    if discuss:
        return "discuss"
    return "handoff_scope" if human else "scope_only"


def topics(rows):
    labels = set()
    for path, row in rows.items():
        modes = {row["before"], row["after"]}
        if "120000" in modes:
            labels.add("symlink")
        if "160000" in modes:
            labels.add("submodule")
        if len(modes) > 1 and "100755" in modes:
            labels.add("executable")
        if not catalog.relative(path):
            labels.add("unusual or hidden path")
        parts = path.lower().split("/")
        leaf = parts[-1]
        tokens = set(re.split("[^a-z0-9]+", path.lower()))
        if leaf in {"agents.md", "claude.md"} or set(parts[:-1]) & {".agents", ".claude", ".codex"}:
            labels.add("agent instructions")
        if tokens & {"acl", "auth", "authz", "oauth", "iam", "permissions", "secrets", "env", "login",
                     "authorization", "authentication", "password", "roles", "credentials"}:
            labels.add("access")
        if tokens & {"deploy", "infra", "terraform", "tf", "workflows", "jenkinsfile", "dockerfile",
                     "codeowners", "gitmodules", "gitlab", "circleci"}:
            labels.add("delivery")
        if tokens & {"migration", "migrations", "schema", "sql", "proto", "graphql", "openapi"}:
            labels.add("data or contract")
        if (leaf in {"go.mod", "go.sum", "package.json", "pyproject.toml", "cargo.toml", "pom.xml",
                     "package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "pipfile", "requirements",
                     "composer.json", "gemfile", "packages.lock.json", "bun.lockb", "deno.json", "deno.jsonc"}
                or leaf.endswith((".lock", ".gradle", ".gradle.kts", ".csproj", ".fsproj", ".vbproj"))
                or re.fullmatch(r"requirements(?:[-_.][a-z0-9_.-]+)?\.(?:txt|in)", leaf)
                or "requirements" in parts[:-1] and leaf.endswith((".in", ".txt"))):
            labels.add("dependencies")
    return sorted(labels)


def questions(report):
    if not report["paths"]:
        return []
    checks = set(report["topics"])
    result = []
    if checks & {"symlink", "submodule"}:
        result.append("Who checked link or submodule targets separately, including any executable files?")
    elif "access" in checks:
        result.append("Which previously denied action must stay denied, and who tested it?")
    elif checks & {"delivery", "executable"}:
        result.append("Who verified the execution targets, credential scope and release rollback?")
    elif "agent instructions" in checks:
        result.append("Who can invoke these instructions, and what files or tools could a session access?")
    elif "data or contract" in checks:
        result.append("Can the old version still read data written during rollout or after rollback?")
    elif "dependencies" in checks:
        result.append("Which dependency versions changed and how did you verify a reproducible build?")
    elif report["counts"].get("D"):
        result.append("What still references the removed paths, including imports and generated clients?")
    if report["cycle"] or report["coedited"]:
        result.append("Which caller and provider versions must work together during deployment and rollback?")
    elif report["callers"]:
        result.append("Which direct callers have compatibility tests, and who checked new or unlisted clients?")
    else:
        result.append("Who could still call this, including jobs, generated clients and external integrations?")
    result.append("Which test demonstrates the intended change and which old behavior must still pass?")
    return result


def receipt(report):
    return dict(schema=1, kind="local_change", observed_at=datetime.now(UTC).isoformat(timespec="seconds"),
                repo=report["name"].lower(), base=report["base"], head=report["head"],
                changed_paths=len(report["paths"]), unmapped_paths=report["unmapped"],
                known_other_callers=None if report["callers"] is None else len(report["callers"]),
                coverage=report["coverage"], decision_link=report["decision_link"])


def inspect(repo, base, head="HEAD", *, name=None, catalog_path=None, decision=None, receipt_path=None):
    """Return the local report, including private paths. Only --receipt writes a selected subset."""
    require(not (catalog_path or receipt_path) or name, "Supply --name OWNER/REPO for catalog or receipt")
    require(not decision or catalog_path, "Supply --catalog with --decision")
    require(not re.fullmatch("[0-9a-fA-F]{64}", base), "Use a SHA-1 checkout. SHA-256 is unsupported.")
    root, protected = checkout(name or "local/checkout", repo, base)
    require(git(root, "rev-parse", "--show-object-format").strip() == b"sha1",
            "This command currently supports SHA-1 repositories only")
    target = current(root) if head == "HEAD" else head.lower()
    rows = diff(root, base.lower(), target)
    try:
        graph = catalog.load(catalog_path) if catalog_path else None
    except (ValueError, RecursionError):
        raise ValueError("Invalid catalog. Inspect it with tools/catalog.py check.") from None
    scope = trace(rows, graph, name, base.lower())
    report = dict(name=name, base=base.lower(), head=target, paths=rows, topics=topics(rows),
                  counts=dict(Counter(row["status"] for row in rows.values())),
                  decision_link=link(decision, graph, scope), **scope)
    report["questions"] = questions(report)
    if head == "HEAD":
        require(current(root) == target, "HEAD moved. Confirm the commit and repeat.")
    if receipt_path:
        require(rows, "No committed changes. No receipt written.")
        path = Path(receipt_path)
        dest = path.parent.resolve(strict=True) / path.name
        require(not any(dest.is_relative_to(p) for p in [*protected, Path(__file__).resolve().parents[1]])
                and ".git" not in dest.parts,
                "Choose a private receipt destination outside the reviewed checkout and factory")
        require(not dest.is_symlink() and not dest.exists(), "Supply a new receipt file")
        write(dest, receipt(report))
    return report


def display(r, details):
    def quantity(n, unit):
        return f"{n} {unit}" + ("" if n == 1 else "s")

    print(f"Base {r['base']}\nHead {r['head']}")
    print("Committed trees only. Confirm the latest target and head separately. No tests or approval.")
    if not r["paths"]:
        print("No committed path changes.")
        return
    changes = [f"{r['counts'][key]} {label}" for key, label in
               [("A", "added"), ("D", "deleted"), ("M", "modified"), ("T", "type changed")]
               if key in r["counts"]]
    print(quantity(len(r["paths"]), "path") + " changed (" + ", ".join(changes) + "). Moves count twice.")
    if r["topics"]:
        print("Inspect", ", ".join(r["topics"]))
    if r["coverage"] == "stale":
        print("Catalog pin differs from base. Refresh the catalog before tracing callers.")
    elif r["coverage"] == "absent":
        print("No catalog. Check callers manually.")
    else:
        callers = r["callers"]
        count = "callers unknown" if callers is None else quantity(len(callers), "other known caller")
        print(quantity(len(r["packages"]), "package") + " touched, " +
              quantity(r["unmapped"], "unmapped path") + f", {count}. Check missing links." +
              (" See --details." if not details else ""))
        if any(p["owner"].lower() == "unassigned" for p in r["packages"] + (callers or [])):
            print("Confirm unassigned owners before relying on this catalog.")
    if r["cycle"]:
        print("A dependency cycle needs joint review.")
    if r["decision_link"] != "absent":
        print({"scope_only": "Spec scope matches. Confirm the implementation independently.",
               "handoff_scope": "Human handoff scope matches. Verify behavior with the project tests.",
               "stale": "Spec scope differs or is incomplete. Revisit the decision.",
               "discuss": "The spec has open questions. Resolve them with its owner."}[r["decision_link"]])
    if details:
        for path, row in r["paths"].items():
            print(row["status"], row["before"], row["after"], json.dumps(path), *row.get("packages", []))
        for p in r["packages"]:
            note = " (also a caller)" if p["id"] in r["coedited"] else ""
            print("Touched", p["id"], p["owner"] + note)
        for p in r["callers"] or []:
            print("Caller", p["distance"], p["id"], p["owner"], p["repo"])
    for question in r["questions"]:
        print("-", question)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--repo", type=Path, required=True, help="trusted local checkout root")
    parser.add_argument("--base", required=True, help="full 40-digit ancestor commit")
    parser.add_argument("--head", default="HEAD", help="full 40-digit commit or HEAD (default)")
    parser.add_argument("--name", metavar="OWNER/REPO", help="required for catalog or receipt")
    parser.add_argument("--catalog", type=Path, dest="catalog_path", metavar="PATH",
                        help="reviewed catalog pinned to the base commit")
    parser.add_argument("--decision", type=Path, help="optional tools/spec.py decision.json")
    parser.add_argument("--details", action="store_true", help="show private paths, packages and owners")
    parser.add_argument("--receipt", type=Path, dest="receipt_path", metavar="NEW_FILE",
                        help="write a minimal private record outside the checkout and factory")
    args = vars(parser.parse_args(argv))
    details = args.pop("details")
    try:
        display(inspect(**args), details)
        if args["receipt_path"]:
            print("Private receipt written.")
        return 0
    except ValueError as exc:
        parser.error(str(exc))
    except (OSError, RuntimeError, subprocess.SubprocessError):
        parser.error("Local Git or file operation failed. Check paths, Git version and permissions.")


if __name__ == "__main__":
    sys.exit(main())
