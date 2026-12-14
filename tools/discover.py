"""Propose a partial package catalog from pinned local commits. Requires developer review."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import sys
import time
import tomllib

if __name__ == "__main__":
    # The factory checkout may itself be one of the inputs.
    sys.dont_write_bytecode = True

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import catalog as schema

SHA = re.compile(r"[a-fA-F0-9]{40}")
NPM = re.compile(r"(?:@[a-z0-9][a-z0-9._~-]*/)?[a-z0-9][a-z0-9._~-]*")
PYTHON = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")
GO = re.compile(r"[A-Za-z0-9][A-Za-z0-9._~-]*(?:/[A-Za-z0-9][A-Za-z0-9._~-]*)*")
OWNERS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")
MANIFESTS = {"package.json": "npm", "pyproject.toml": "python", "go.mod": "go"}
REVIEW_SEPARATELY = {
    "go.work", "Cargo.toml", "pom.xml", "setup.py", "setup.cfg",
    "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts",
    "cdk.json", "samconfig.toml", "samconfig.yaml", "samconfig.yml",
}
MAX_REPOS = 16
MAX_TREE = 16 * 1024 * 1024
MAX_FILES = 300
MAX_MANIFEST = 256 * 1024
MAX_TOTAL = 8 * 1024 * 1024
MAX_EDGES = 100


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def git(root, *args, limit=16384):
    """Use only raw Git plumbing. Never use checkout, filters, external diffs or lazy fetch."""
    env = {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_ALLOW_PROTOCOL": "", "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"}
    command = ["git", "--no-pager", "--no-lazy-fetch", "--no-replace-objects", "--no-optional-locks",
               "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
               "-c", "protocol.allow=never", "-c", "gc.auto=0", "-c", "maintenance.auto=false",
               "-C", str(root), *args]
    stop = time.monotonic() + 15
    with subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process:
        try:
            data = bytearray()
            with selectors.DefaultSelector() as poll:
                poll.register(process.stdout, selectors.EVENT_READ)
                while True:
                    remaining = stop - time.monotonic()
                    require(remaining > 0 and poll.select(remaining), "Git read timed out")
                    block = os.read(process.stdout.fileno(), 65536)
                    if not block:
                        break
                    data.extend(block)
                    require(len(data) <= limit, "Git output exceeded the size limit")
            require(process.wait(timeout=max(0, stop - time.monotonic())) == 0,
                    "local Git read failed, check Git version, trust and object availability")
            return bytes(data)
        except BaseException:
            process.kill()
            raise


def checkout(repo, location, revision):
    require(schema.repo_name(repo), "expected OWNER/NAME")
    require(SHA.fullmatch(revision) and revision != "0" * 40,
            "pin each revision to a full 40-digit Git commit ID")
    require(str(location).strip(), "supply an explicit local checkout")
    root = Path(location).resolve(strict=True)
    require(root.is_dir(), "expected a trusted local checkout")
    info = git(root, "rev-parse", "--path-format=absolute", "--show-toplevel",
               "--git-dir", "--git-common-dir").splitlines()
    require(len(info) == 3 and Path(os.fsdecode(info[0])).resolve() == root,
            "supply the exact checkout root")
    require(git(root, "cat-file", "-t", revision).strip() == b"commit", "expected a commit object")
    # Output in another registered checkout can dirty a peer's branch. Include
    # detached and locked trees. Porcelain -z preserves spaces and newlines.
    listing = git(root, "worktree", "list", "--porcelain", "-z", limit=2 * 1024 * 1024)
    peers = [Path(os.fsdecode(line[9:])) for line in listing.split(b"\0") if line.startswith(b"worktree ")]
    require(peers and all(path.is_absolute() for path in peers), "Cannot identify worktree locations")
    protected = [Path(os.fsdecode(p)).resolve() for p in info]
    return root, protected + [p.resolve() for p in peers]


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def npm_reference(key, spec):
    return (len(key) <= 214 and NPM.fullmatch(key) and isinstance(spec, str)
            and re.fullmatch(r"(?:workspace:)?[A-Za-z0-9.*+^~<>=| _-]+", spec))


def npm(text, gaps):
    data = json.loads(text, object_pairs_hook=unique)
    name = data.get("name")
    require(isinstance(name, str) and len(name) <= 214 and NPM.fullmatch(name), "missing npm name")
    deps, review = set(), set()
    for key, spec in data.get("dependencies", {}).items():
        if key in data.get("optionalDependencies", {}):
            continue
        if npm_reference(key, spec):
            deps.add(key)
        else:
            gaps["npm nonstandard or indirect locator omitted"] += 1
    for section in ("devDependencies", "optionalDependencies", "peerDependencies"):
        declarations = data.get(section, {})
        if declarations:
            gaps[f"npm {section} sections excluded"] += 1
            for key, spec in declarations.items():
                if npm_reference(key, spec):
                    review.add((key, section))
    return name, deps, review


def canonical(name):
    return re.sub(r"[-_.]+", "-", name.lower())


def python_reference(spec):
    if not isinstance(spec, str):
        return None
    match = re.fullmatch(
        r"\s*([a-zA-Z0-9._-]+)(?:\[[a-zA-Z0-9._, -]+\])?\s*(?:[=<>!~][a-zA-Z0-9.,<>!~=+* _-]*)?",
        spec)
    if match and len(match[1]) <= 214 and PYTHON.fullmatch(match[1]):
        return canonical(match[1])


def python_project(text, gaps):
    data = tomllib.loads(text)["project"]
    name = data.get("name")
    require(isinstance(name, str) and len(name) <= 214 and PYTHON.fullmatch(name), "invalid Python name")
    deps, review = set(), set()
    declarations = data.get("dependencies", [])
    require(isinstance(declarations, list), "expected dependencies list")
    for spec in declarations:
        dep = python_reference(spec)
        if dep:
            deps.add(dep)
        else:
            gaps["conditional, URL or unsupported Python declaration omitted"] += 1
    if "dependencies" in data.get("dynamic", []) or data.get("optional-dependencies"):
        gaps["dynamic or optional Python sections excluded"] += 1
    for group in data.get("optional-dependencies", {}).values():
        if isinstance(group, list):
            for spec in group:
                dep = python_reference(spec)
                if dep:
                    review.add((dep, "optional-dependencies"))
    return canonical(name), deps, review


def go_module(text, gaps):
    names, deps = [], set()
    block = False
    uncertain = False
    for raw in text.splitlines():
        line, _, note = raw.partition("//")
        fields = line.split()
        if not fields:
            continue
        if fields[0] in {"replace", "exclude"}:
            uncertain = True
        elif fields[0] == "module" and len(fields) == 2:
            names.append(fields[1])
        elif fields == ["require", "("]:
            block = True
        elif fields == [")"]:
            block = False
        elif block or fields[0] == "require":
            parts = fields if block else fields[1:]
            if (len(parts) == 2 and GO.fullmatch(parts[0]) and parts[1].startswith("v")
                    and not note.strip().startswith("indirect")):
                deps.add(parts[0])
            else:
                gaps["Go indirect or unsupported requirement omitted"] += 1
    require(len(names) == 1 and len(names[0]) <= 240 and GO.fullmatch(names[0]), "invalid module")
    if uncertain or block:
        gaps["Go requirements suppressed due to replacements, exclusions or invalid block"] += 1
        deps.clear()
    return names[0], deps, set()


def inspect_repo(root, commit, budget):
    """Return static names and direct dependency candidates. Keep raw files and logs private."""
    tree = git(root, "ls-tree", "-r", "-z", "--full-tree", commit, limit=MAX_TREE)
    found, owners, gaps, skipped = [], set(), Counter(), []
    for record in tree.split(b"\x00"):
        if not record:
            continue
        header, raw = record.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        name = raw.decode("utf-8", errors="replace")
        if kind == "commit":
            gaps["submodule skipped"] += 1
            continue
        if name in OWNERS and mode in ("100644", "100755"):
            owners.add(name)
        parts = name.split("/")
        filename = parts.pop()
        if filename not in MANIFESTS:
            if filename in REVIEW_SEPARATELY:
                gaps["other build or workspace file, verify separately"] += 1
            continue
        if mode not in ("100644", "100755") or kind != "blob":
            gaps["non-regular manifest skipped"] += 1
            continue
        path = "/".join(parts) or "."
        if (not schema.relative(path, root=True)
                or any(p.lower() in {"vendor", "node_modules"} for p in parts)):
            gaps["excluded or unsupported manifest path"] += 1
            continue
        budget["files"] += 1
        require(budget["files"] <= MAX_FILES, "more than 300 manifests, split the input")
        require(SHA.fullmatch(oid), "unsupported object ID")
        size = int(git(root, "cat-file", "-s", oid))
        if size > MAX_MANIFEST:
            gaps["manifest larger than 256 KiB skipped"] += 1
            skipped.append(name)
            continue
        budget["bytes"] += size
        require(budget["bytes"] <= MAX_TOTAL, "more than 8 MiB of manifests, split the input")
        data = git(root, "cat-file", "blob", oid, limit=MAX_MANIFEST)
        require(len(data) == size, "manifest size changed during read")
        ecosystem = MANIFESTS[filename]
        parser = {"npm": npm, "python": python_project, "go": go_module}[ecosystem]
        try:
            package, deps, review = parser(data.decode("utf-8-sig"), gaps)
        except (ValueError, KeyError, AttributeError, TypeError, RecursionError, OverflowError):
            gaps[f"invalid, unnamed or unsupported {filename}"] += 1
            skipped.append(name)
            continue
        found.append((path, ecosystem, package, deps, review))
    if not found:
        gaps["no supported named packages"] += 1
    return found, [p for p in OWNERS if p in owners], dict(gaps), skipped


def identifier(repo, root, name):
    slug = re.sub("[^a-z0-9]+", "-", name.lower()).strip("-")[:44].rstrip("-")
    token = sha256(f"{repo.lower()}/{root}".encode()).hexdigest()[:10]
    return f"pkg-{slug}-{token}"


def discover(sources):
    require(0 < len(sources) <= MAX_REPOS, "supply 1–16 repositories")
    budget, protected = Counter(), []
    repos, coverage, packages, details = [], [], [], []
    seen = set()
    names, requests, conditional = defaultdict(set), defaultdict(set), defaultdict(set)
    for repo, location, commit in sorted(sources, key=lambda item: item[0].lower()):
        require(repo.lower() not in seen, "duplicate repository name")
        seen.add(repo.lower())
        root, paths = checkout(repo, location, commit)
        require(root not in protected, "duplicate checkout")
        protected.extend(paths)
        commit = commit.lower()
        manifests, owners, gaps, skipped = inspect_repo(root, commit, budget)
        repos.append(dict(repo=repo, revision=commit, owner="unassigned", system="unclassified"))
        coverage.append(dict(repo=repo, revision=commit, codeowners_files=owners, gaps=gaps,
                             manifests_needing_review=skipped))
        grouped = defaultdict(list)
        for row in manifests:
            grouped[row[0].casefold()].append(row)
        for _, rows in sorted(grouped.items()):
            path = rows[0][0]
            if len({item[0] for item in rows}) != 1:
                gaps["case-colliding roots omitted"] = gaps.get("case-colliding roots omitted", 0) + 1
                continue
            uid = identifier(repo, path, rows[0][2])
            labels = []
            for _, ecosystem, name, deps, review in rows:
                names[ecosystem, name].add(uid)
                requests[uid].update((ecosystem, dep) for dep in deps)
                conditional[uid].update((ecosystem, dep, section) for dep, section in review)
                labels.append(dict(ecosystem=ecosystem, name=name))
            packages.append(dict(id=uid, repo=repo, root=path, owner="unassigned", depends_on=[]))
            details.append(dict(id=uid, repo=repo, root=path, names=labels, owner="unassigned",
                                verify_combined_root=len(rows) > 1, omitted=Counter()))
    require(len({p["id"] for p in packages}) == len(packages), "package ID collision")
    for item, detail in zip(packages, details, strict=True):
        matches = set()
        edge_evidence = []
        for key in sorted(requests[item["id"]]):
            possible = names.get(key, set())
            if not possible:
                detail["omitted"]["unmatched"] += 1
            elif len(possible) > 1:
                detail["omitted"]["ambiguous"] += 1
            elif item["id"] in possible:
                detail["omitted"]["self_or_same_root"] += 1
            else:
                matches.update(possible)
                edge_evidence.append(dict(ecosystem=key[0], name=key[1], target=next(iter(possible))))
        if len(matches) > MAX_EDGES:
            detail["omitted"]["too_many_candidates"] = len(matches)
        else:
            item["depends_on"] = sorted(matches)
            detail["candidate_edges"] = edge_evidence
        # Keep optional and development declarations out of the graph. Report
        # only unique matches in the supplied checkouts, without raw versions.
        questions = defaultdict(set)
        for ecosystem, name, section in conditional[item["id"]]:
            possible = names.get((ecosystem, name), ())
            if len(possible) == 1:
                target = next(iter(possible))
                if target != item["id"] and target not in matches:
                    questions[ecosystem, name, target].add(section)
        if len(questions) > MAX_EDGES:
            detail["omitted"]["too_many_review_only"] = len(questions)
        elif questions:
            detail["review_only"] = [
                dict(ecosystem=e, name=n, target=t, sections=sorted(sections))
                for (e, n, t), sections in sorted(questions.items())]
    catalog = dict(schema=1, imports=[],
                   domains=[dict(id="unclassified", owner="unassigned")],
                   systems=[dict(id="unclassified", domain="unclassified", owner="unassigned")],
                   repositories=repos, packages=packages)
    report = dict(
        status="DRAFT • developer review required",
        review=[
            "Confirm repository identities and commits. Assign real domains, systems and owners.",
            "Check listed CODEOWNERS files manually. Confirm every package root and contract.",
            "Verify every inferred edge against actual resolution. Add missing runtime and cross-language links.",
            "Check omitted, generated, vendored, optional, unsupported and unscanned packages.",
        ],
        repositories=coverage, packages=details,
        duplicate_names=[dict(ecosystem=e, name=n, candidates=sorted(ids))
                         for (e, n), ids in sorted(names.items()) if len(ids) > 1],
    )
    if packages:
        validated = schema.validate(catalog)
        report["warnings"] = validated["warnings"]
        report["cycles"] = validated["cycles"]
        require(len(json.dumps(catalog, indent=2).encode()) + 1 <= schema.FILE_BYTES,
                "catalog would exceed the byte limit, split the input")
    return catalog, report, protected


def write(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w",
                   encoding="utf8") as stream:
        json.dump(data, stream, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", nargs=3, action="append", required=True,
                        metavar=("OWNER/NAME", "CHECKOUT", "COMMIT"))
    parser.add_argument("--out", type=Path, required=True, help="new directory outside all input checkouts")
    args = parser.parse_args(argv)
    try:
        catalog, review, protected = discover(args.repo)
        require(not args.out.is_symlink(), "output directory cannot be a symlink")
        target = args.out.resolve(strict=False)
        require(not any(target.is_relative_to(root) for root in protected),
                "output must be outside input repositories")
        target.mkdir(mode=0o700, exist_ok=False)
        write(target / "review.json", review)
        if not catalog["packages"]:
            print("No named packages detected. Read review.json. No catalog written.", file=sys.stderr)
            return 1
        write(target / "catalog.json", catalog)
        count = len(catalog["packages"])
        edges = sum(len(p["depends_on"]) for p in catalog["packages"])
        print(f"Proposed {count} package roots and {edges} edges. Review catalog.json and review.json before use.")
        questions = sum(len(d.get("review_only", [])) for d in review["packages"])
        if questions:
            print(f"Additional matches to check in review.json · {questions}. Excluded from the graph.")
        return 0
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "local Git or filesystem operation failed")


if __name__ == "__main__":
    sys.exit(main())
