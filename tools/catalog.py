"""Read a pinned local software catalog and trace package impacts. No network or Git."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import re
import sys

LIMITS = {"domains": 128, "systems": 256, "repositories": 512, "packages": 2000}
FILE_BYTES = 2 * 1024 * 1024
TOTAL_BYTES = 8 * 1024 * 1024
MAX_FILES = 64
MAX_DEPTH = 8
ID = re.compile(r"[a-z][a-z0-9-]{0,63}")
OWNER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}(?:/[A-Za-z0-9][A-Za-z0-9_.-]{0,63})?")
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
FIELDS = {"domains": "id owner", "systems": "id domain owner",
          "repositories": "repo system owner revision", "packages": "id repo root owner depends_on"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON field in catalog")
    return obj


def relative(value, *, root=False):
    if value == "." and root:
        return True
    return (isinstance(value, str) and len(value) <= 240 and value.count("/") < 20
            and all(re.fullmatch(r"[a-zA-Z0-9_@][a-zA-Z0-9._+@ -]*", part)
                    and part[-1] not in " ." for part in value.split("/")))


def repo_name(value):
    return (isinstance(value, str) and REPO.fullmatch(value)
            and value.split("/")[1] not in (".", "..") and not value.lower().endswith(".git"))


def collect(data, tables):
    require(isinstance(data, dict) and type(data.get("schema")) is int and data["schema"] == 1,
            "Expected catalog schema 1")
    require(set(data) <= {"schema", "imports", *LIMITS}, "Unrecognized catalog section")
    for key, maximum in LIMITS.items():
        rows = data.get(key, [])
        require(isinstance(rows, list) and len(rows) + len(tables[key]) <= maximum,
                f"Use a list with at most {maximum} total {key}")
        tables[key].extend(rows)
    includes = data.get("imports", [])
    require(isinstance(includes, list) and len(includes) < MAX_FILES, "Invalid import list")
    for item in includes:
        require(isinstance(item, dict) and set(item) == {"path", "sha256"}
                and relative(item["path"]) and item["path"].endswith(".json")
                and isinstance(item["sha256"], str) and re.fullmatch("[0-9a-f]{64}", item["sha256"]),
                "Use a relative JSON import and a lowercase SHA-256 pin")
    require(includes or any(data.get(key) for key in LIMITS), "Empty catalog fragment")
    return includes


def load(path):
    """Load a root plus pinned descendants. The root's raw digest binds every edge."""
    tables = {key: [] for key in LIMITS}
    seen = set()
    total = 0

    def visit(source, depth, pin=None):
        nonlocal total
        require(depth <= MAX_DEPTH and len(seen) < MAX_FILES, "Import tree exceeds size or depth limit")
        key = str(source).casefold()
        require(key not in seen, "Repeated catalog import")
        seen.add(key)
        require(not source.is_symlink() and source.is_file(), "Expected a regular local catalog file")
        size = source.stat().st_size
        require(size <= FILE_BYTES and total + size <= TOTAL_BYTES, "Catalog exceeds byte limit")
        with source.open("rb") as stream:
            raw = stream.read(FILE_BYTES + 1)
        require(len(raw) == size, "Catalog changed while reading")
        total += len(raw)
        sha = hashlib.sha256(raw).hexdigest()
        require(pin is None or sha == pin, f"SHA-256 mismatch for {source.name}")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        for inc in collect(data, tables):
            child = source.parent / inc["path"]
            require(child.resolve(strict=True) == child, "Catalog imports cannot traverse symbolic links")
            visit(child, depth + 1, inc["sha256"])
        return sha

    try:
        source = Path(path)
        digest = visit(source.parent.resolve(strict=True) / source.name, 0)
    except (OSError, RuntimeError, TypeError, UnicodeError):
        raise ValueError("Cannot read local UTF-8 catalog or import") from None
    return finish(tables, digest)


def validate(data):
    """Validate a self-contained draft in memory. Use load() to read imports."""
    tables = {key: [] for key in LIMITS}
    require(not collect(data, tables), "Use load(path) for catalogs with imports")
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    require(len(raw) <= FILE_BYTES, "Catalog exceeds byte limit")
    return finish(tables, hashlib.sha256(raw).hexdigest())


def graphs(packages):
    direct = {p["id"]: p["depends_on"] for p in packages}
    reverse = {name: [] for name in direct}
    for name, deps in direct.items():
        for dep in deps:
            require(dep in direct, f"Unknown dependency {dep} on {name}")
            reverse[dep].append(name)
    return direct, reverse


def components(edges, reverse):
    """Find nontrivial strongly connected components without a recursion limit."""
    seen, order = set(), []
    for root in edges:
        stack = [(root, False)]
        while stack:
            name, finished = stack.pop()
            if finished:
                order.append(name)
            elif name not in seen:
                seen.add(name)
                stack.append((name, True))
                stack.extend((neighbor, False) for neighbor in edges[name])
    seen.clear()
    groups = []
    for root in reversed(order):
        group, todo = [], [root]
        while todo:
            name = todo.pop()
            if name not in seen:
                seen.add(name)
                group.append(name)
                todo.extend(reverse[name])
        if len(group) > 1:
            groups.append(sorted(group))
    return sorted(groups)


def finish(tables, digest):
    index, warnings = {}, []

    def note(message, names):
        names = sorted(names)
        if names:
            examples = ", ".join(names[:5]) + (" …" if len(names) > 5 else "")
            warnings.append(f"{message} ({len(names)}) — {examples}")

    for key, required in FIELDS.items():
        records, known = {}, set()
        fields = set(required.split())
        extra = {"contract", "test"} if key == "packages" else set()
        for row in tables[key]:
            require(isinstance(row, dict) and fields <= row.keys() <= fields | extra,
                    f"Missing or unrecognized {key} fields")
            name = row["repo"] if key == "repositories" else row["id"]
            require(isinstance(name, str) and (repo_name(name) if key == "repositories" else ID.fullmatch(name)),
                    f"Malformed identity in {key}")
            require(name.casefold() not in known, f"Duplicate {key} entry {name}")
            known.add(name.casefold())
            require(isinstance(row["owner"], str) and OWNER.fullmatch(row["owner"]), f"Invalid owner on {name}")
            records[name] = row.copy()
        index[key] = dict(sorted(records.items()))
        note(f"Unassigned {key}", [k for k, v in records.items() if v["owner"].lower() == "unassigned"])
    require(index["packages"], "Catalog needs at least one package")
    for child, reference, parent in (("systems", "domain", "domains"),
                                     ("repositories", "system", "systems"),
                                     ("packages", "repo", "repositories")):
        used = set()
        for name, row in index[child].items():
            target = row[reference]
            require(isinstance(target, str) and target in index[parent], f"Unknown {reference} on {name}")
            used.add(target)
        note(f"{parent.capitalize()} without {child}", set(index[parent]) - used)
    for repo, row in index["repositories"].items():
        revision = row["revision"]
        require(isinstance(revision, str) and re.fullmatch("[0-9a-f]{40}", revision)
                and revision != "0" * 40, f"Expected a full commit SHA on {repo}")
    roots = set()
    packages = index["packages"]
    for name, row in packages.items():
        require(relative(row["root"], root=True), f"Invalid package root on {name}")
        pair = (row["repo"], row["root"].casefold())
        require(pair not in roots, f"Ambiguous package root on {name}")
        roots.add(pair)
        deps = row["depends_on"]
        require(isinstance(deps, list) and len(deps) <= 100
                and all(isinstance(dep, str) and ID.fullmatch(dep) for dep in deps)
                and name not in deps and len(set(deps)) == len(deps), f"Invalid dependency list on {name}")
        row["depends_on"] = sorted(deps)
        for field in ("contract", "test"):
            require(field not in row or relative(row[field]), f"Invalid {field} path on {name}")
    for field in ("contract", "test"):
        note(f"Missing {field} paths", [name for name, row in packages.items() if field not in row])
    direct, reverse = graphs(packages.values())
    note("No known internal links", [name for name in direct if not direct[name] and not reverse[name]])
    cycles = components(direct, reverse)
    if cycles:
        warnings.append(f"Review each of the {len(cycles)} cyclic groups as a unit.")
    return dict(schema=1, catalog_sha256=digest, warnings=warnings, cycles=cycles,
                **{key: list(rows.values()) for key, rows in index.items()})


def distance(edges, start):
    todo, visited = deque([start]), {start: 0}
    while todo:
        name = todo.popleft()
        for neighbor in edges[name]:
            if neighbor not in visited:
                visited[neighbor] = visited[name] + 1
                todo.append(neighbor)
    del visited[start]
    return visited


def impact_of(loaded, package):
    """Trace transitive providers and consumers, once each per direction."""
    packages = {p["id"]: p for p in loaded["packages"]}
    require(isinstance(package, str) and package in packages, "Unknown package")
    repos = {r["repo"]: r for r in loaded["repositories"]}
    systems = {s["id"]: s for s in loaded["systems"]}

    def details(key):
        pkg = packages[key]
        repo = repos[pkg["repo"]]
        return dict(repo=repo["repo"], revision=repo["revision"], owner=pkg["owner"],
                    root=pkg["root"], system=repo["system"], domain=systems[repo["system"]]["domain"],
                    contract=pkg.get("contract"), test=pkg.get("test"))

    def linked(edges):
        hops = distance(edges, package)
        return [dict(id=name, distance=hops[name], **details(name))
                for name in sorted(hops, key=lambda x: (hops[x], x))]

    direct, reverse = graphs(packages.values())
    return dict(package=package, **details(package), catalog_sha256=loaded["catalog_sha256"],
                consumers=linked(reverse), dependencies=linked(direct),
                warnings=loaded["warnings"], cycles=loaded["cycles"])


def impact(path, package):
    return impact_of(load(path), package)


def locate_of(loaded, repo, relative_file):
    require(repo_name(repo) and relative(relative_file), "Expected OWNER/REPO and a relative file path")
    choices = [p for p in loaded["packages"] if p["repo"].casefold() == repo.casefold()
               and (p["root"] == "." or relative_file == p["root"]
                    or relative_file.startswith(p["root"] + "/"))]
    require(choices, "No catalog package covers this repository path")
    selected = max(choices, key=lambda p: 0 if p["root"] == "." else len(p["root"]))
    return impact_of(loaded, selected["id"])


def locate(path, repo, relative_file):
    return locate_of(load(path), repo, relative_file)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("check", "impact", "locate"):
        cmd = sub.add_parser(action)
        cmd.add_argument("catalog", type=Path)
        if action == "impact":
            cmd.add_argument("package")
        if action == "locate":
            cmd.add_argument("repo")
            cmd.add_argument("relative_file")
    args = parser.parse_args(argv)
    try:
        loaded = load(args.catalog)
        if args.action == "impact":
            result = impact_of(loaded, args.package)
        elif args.action == "locate":
            result = locate_of(loaded, args.repo, args.relative_file)
        else:
            result = dict(loaded, **{key: len(loaded[key]) for key in LIMITS})
    except ValueError as err:
        print("Catalog stopped", ascii(str(err)), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
