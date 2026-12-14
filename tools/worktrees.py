"""Compare task declarations or plan, create and inspect local Git worktrees."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    if not __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.file_scope import collisions


TASK_FIELDS = ("id", "purpose", "writes", "reads")
STATES = {"pending", "ready", "changed", "conflict"}
MAX_TASKS = 12
SCOPE_FILE = "factory-scope-v1.json"


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    ensure(len(result) == len(pairs), "Duplicate JSON field")
    return result


def git(repo, *args):
    # No inherited Git overrides, lazy network fetches, hooks or optional index refreshes.
    env = dict(PATH=os.environ.get("PATH", os.defpath), GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0",
               GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", GIT_LFS_SKIP_SMUDGE="1",
               LC_ALL="C")
    command = ["git", "--no-pager", "--no-optional-locks", "-C", str(repo),
               "-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false",
               "-c", "submodule.recurse=false", "-c", "maintenance.auto=false",
               "-c", "gc.auto=0", *args]
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                                env=env, timeout=300 if args[:2] == ("worktree", "add") else 60)
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError(f"Git {args[0]} unavailable or timed out") from None
    if result.returncode:
        raise ValueError(f"Git {args[0]} failed. Check the checkout, local base, refs and disk space.")
    return os.fsdecode(result.stdout).removesuffix("\n")


def validate(manifest):
    ensure(isinstance(manifest, dict) and set(manifest) == {"base", "tasks"}, "Expected base and tasks")
    base, tasks = manifest["base"], manifest["tasks"]
    ensure(isinstance(base, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+/-]{0,159}", base),
           "Use a local branch of 1 to 160 ASCII letters, digits, . _ + / or - starting with a letter or digit")
    ensure(isinstance(tasks, list) and 1 <= len(tasks) <= MAX_TASKS,
           f"Choose between 1 and {MAX_TASKS} tasks")
    ids = set()
    for task in tasks:
        ensure(isinstance(task, dict) and set(task) == set(TASK_FIELDS),
               "Each task needs id, purpose, writes and reads")
        key = task["id"]
        ensure(isinstance(key, str) and re.fullmatch(r"[a-z][a-z0-9-]{0,39}", key)
               and "--" not in key and key not in ids, "Use distinct lowercase task slugs")
        ids.add(key)
        purpose = task["purpose"]
        ensure(isinstance(purpose, str) and purpose.strip() and purpose.isprintable()
               and len(purpose) <= 240, f"{key} needs a short, single-line purpose")
        ensure(task["writes"] or task["reads"], f"Declare at least one path for {key}")
        if task["writes"] == ["."]:
            ensure(task["reads"] == [], "A project session covers the full repository")
            continue
        for kind in ("writes", "reads"):
            paths = task[kind]
            ensure(isinstance(paths, list) and len(paths) <= 40, f"Use up to 40 {kind} per task")
            for path in paths:
                ensure(isinstance(path, str) and len(path) <= 240 and path.count("/") < 16
                       and all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_+. -]*", p)
                               and p[-1] not in " ." for p in path.split("/")),
                       f"{key} needs exact repository-relative files")
    for before, after in collisions((t["id"], t) for t in tasks):
        raise ValueError(f"Path overlap between {before[0]} and {after[0]} at {after[2]}")


def compare(manifests):
    """Check declarations for one repository across clones, without opening Git."""
    ensure(2 <= len(manifests) <= 64, "Compare 2 to 64 worktree manifests for the same repository")
    rows, ids, repeated, bases = [], set(), set(), set()
    for index, manifest in enumerate(manifests, 1):
        validate(manifest)
        bases.add(manifest["base"])
        for task in manifest["tasks"]:
            name = task["id"]
            label = f"{index}/{name}"
            rows.append((label, task))
            if name in ids:
                repeated.add(name)
            ids.add(name)
    ensure(len(rows) <= 128, "Compare at most 128 tasks at once")
    pairs, involved, examples = set(), set(), []
    for a, b in collisions(rows):
        pair = a[0], b[0]
        if pair in pairs:
            continue
        pairs.add(pair)
        involved.update(pair)
        if len(examples) < 50:
            examples.append([dict(task=task, access=kind, path=path) for task, kind, path in (a, b)])
    return dict(manifests=len(manifests), tasks=len(rows), same_base_name=len(bases) == 1,
                repeated_task_ids=sorted(repeated), tasks_with_file_overlap=len(involved),
                overlapping_pairs=len(pairs), examples=examples, omitted_pairs=len(pairs) - len(examples),
                note="Task labels use input position and ID. Verify repository, commits and shared contracts separately.")


def read_manifest(path):
    ensure(path.is_file() and path.stat().st_size <= 512 * 1024,
           "Use a regular worktree manifest of at most 512 KiB")
    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)


def check_tree(repo, sha, tasks):
    # Resolve each path component at the approved commit. A symlink or submodule
    # is never accepted as a parent of a proposed new file.
    reads = {name for t in tasks for name in t["reads"]}
    paths = reads | {name for t in tasks for name in t["writes"]}
    if paths == {"."}:
        # A whole-project declaration claims no specific file at the base.
        return set()
    levels = {}
    for name in paths:
        parts = name.split("/")
        for index in range(1, len(parts) + 1):
            levels.setdefault(index, set()).add("/".join(parts[:index]))
    modes = {}
    for level in levels.values():
        output = git(repo, "ls-tree", "--full-tree", "-z", sha, "--", *sorted(level))
        for entry in output.split("\0"):
            if entry:
                meta, path = entry.split("\t", 1)
                modes[path] = meta.split(" ", 1)[0]
    for path in set.union(*levels.values()):
        if path not in paths:
            ensure(modes.get(path) in (None, "040000"), f"Invalid parent at {path}")
        elif path in reads or path in modes:
            ensure(modes.get(path) in ("100644", "100755"), f"Expected a regular base file at {path}")
    return paths & modes.keys()


def checkout(repo):
    root = Path(repo).resolve(strict=True)
    ensure(root.is_dir() and str(root).isprintable() and root.name
           and Path(git(root, "rev-parse", "--show-toplevel")).resolve() == root,
           "Point --repo at the root of a trusted local Git checkout")
    return root


def registered(repo):
    records = {}
    for block in git(repo, "worktree", "list", "--porcelain", "-z").split("\0\0"):
        if not block:
            continue
        row = {}
        for line in block.split("\0"):
            field, _, value = line.partition(" ")
            row[field] = value
        records[row["worktree"]] = row
    return records


def declaration(task):
    return {k: task[k] for k in TASK_FIELDS}


def record_scope(common, row, base, sha):
    """Store the original declaration beside this worktree's private Git index."""
    admin = Path(git(row["path"], "rev-parse", "--absolute-git-dir")).resolve(strict=True)
    ensure(admin.parent == common / "worktrees", "Unexpected worktree metadata directory")
    data = dict(base=base, base_sha=sha, task=declaration(row))
    fd = os.open(admin / SCOPE_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf8") as stream:
        json.dump(data, stream, sort_keys=True)
        stream.write("\n")


def active_scopes(common):
    """Read only factory declarations. An ordinary Git worktree has no record."""
    folder = common / "worktrees"
    records = {}
    if not os.path.lexists(folder):
        return records
    ensure(folder.is_dir() and not folder.is_symlink(), "Check the Git worktrees directory")
    for admin in folder.iterdir():
        path = admin / SCOPE_FILE
        if admin.is_symlink() or not os.path.lexists(path):
            continue
        try:
            ensure(not path.is_symlink() and path.is_file() and path.stat().st_size <= 32768,
                   "Invalid scope file")
            value = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)
            ensure(isinstance(value, dict) and set(value) == {"base", "base_sha", "task"}
                   and isinstance(value["base_sha"], str)
                   and re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", value["base_sha"]),
                   "Invalid scope fields")
            validate(dict(base=value["base"], tasks=[value["task"]]))
        except (OSError, ValueError, RecursionError):
            raise ValueError(f"Inspect invalid factory scope at {path}") from None
        records[admin] = value
    return records


def inspect_task(task, base, sha, registry, refs, common, tracked, scopes):
    path = Path(task["path"])
    expected = "refs/heads/" + task["branch"]
    record = registry.get(str(path))
    own = None
    if record is not None:
        link = path / ".git"
        if (path.is_symlink() or link.is_symlink() or not link.is_file()
                or record.get("branch") != expected or "prunable" in record or "locked" in record):
            return "conflict"
        if (checkout(path) != path or (path / git(path, "rev-parse", "--git-common-dir")).resolve() != common
                or git(path, "symbolic-ref", "HEAD") != expected):
            return "conflict"
        own = Path(git(path, "rev-parse", "--absolute-git-dir")).resolve(strict=True)
        if own not in scopes or scopes[own]["base"] != base or scopes[own]["task"] != declaration(task):
            return "conflict"
        if scopes[own]["base_sha"] != sha:
            return "changed"
    for admin, peer in scopes.items():
        if admin != own:
            # Both declarations are valid alone. Apply the same collision rules as one manifest.
            try:
                validate(dict(base=base, tasks=[declaration(task), peer["task"]]))
            except ValueError:
                return "conflict"
    if record is None:
        ref = expected.casefold()
        if (os.path.lexists(path) or "refs/heads/factory" in refs
                or any(name == ref or name.startswith(ref + "/") for name in refs)
                or any(row.get("branch", "").casefold() == ref for row in registry.values())):
            return "conflict"
        return "pending"
    for name in task["reads"] + task["writes"]:
        if name == ".":
            continue
        local = path / name
        if local.resolve() != local:
            return "conflict"
        if name in tracked and not local.is_file():
            return "changed"
        if name not in tracked and os.path.lexists(local):
            return "changed"
    if record.get("HEAD") != sha or git(path, "status", "--porcelain=v1", "-z", "--untracked-files=normal"):
        return "changed"
    return "ready"


def container_for(repo):
    root = repo.with_name(repo.name + ".worktrees")
    ensure(not root.is_symlink() and (not root.exists() or root.is_dir())
           and not os.path.lexists(root / ".git"), "Unsafe sibling worktree directory")
    return root


def report(repo, manifest, mode="plan"):
    validate(manifest)
    root = checkout(repo)
    folder = container_for(root)
    base = manifest["base"]
    ref = "refs/heads/" + base
    git(root, "check-ref-format", ref)
    sha = git(root, "rev-parse", "--verify", ref + "^{commit}")
    ensure(re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", sha), "Invalid base commit")
    tracked = check_tree(root, sha, manifest["tasks"])
    rows = [dict(task, path=str(folder / task["id"]), branch="factory/" + task["id"])
            for task in manifest["tasks"]]
    data = dict(schema=1, repo=str(root), base=base, base_sha=sha, tasks=rows)
    fingerprint = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    data.update(mode=mode, approval=hashlib.sha256(fingerprint).hexdigest())
    registry = registered(root)
    common = (root / git(root, "rev-parse", "--git-common-dir")).resolve()
    scopes = active_scopes(common)
    refs = set(git(root, "for-each-ref", "--format=%(refname)", "refs/heads").casefold().splitlines())
    for row in rows:
        row["status"] = inspect_task(row, base, sha, registry, refs, common, tracked, scopes)
    return data


def recheck(snapshot):
    """Verify immutable plan fields, refresh the live states and return a status report."""
    try:
        ensure(isinstance(snapshot, dict) and snapshot["mode"] in ("plan", "create", "status")
               and type(snapshot["schema"]) is int and isinstance(snapshot["repo"], str),
               "Invalid worktree report")
        tasks = [declaration(row) for row in snapshot["tasks"]]
        current = report(snapshot["repo"], dict(base=snapshot["base"], tasks=tasks), "status")
        comparable = dict(current, mode=snapshot["mode"], tasks=[])
        for task, original in zip(current["tasks"], snapshot["tasks"], strict=True):
            ensure(original["status"] in STATES, "Unknown worktree status")
            comparable["tasks"].append(dict(task, status=original["status"]))
        ensure(comparable == snapshot, "Worktree approval or base changed. Review a fresh plan.")
        return current
    except (KeyError, TypeError, OSError, RuntimeError):
        raise ValueError("Invalid worktree report or inaccessible checkout") from None


def create(repo, manifest, approval, *, require_new=False):
    """Serialize local factory creators without a persistent lock file or global registry."""
    import fcntl

    root = checkout(repo)
    common = (root / git(root, "rev-parse", "--git-common-dir")).resolve(strict=True)
    fd = os.open(common, os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Another factory creator is active. Check status and retry.") from None
        return _create_locked(root, manifest, approval, common, require_new)
    finally:
        os.close(fd)


def _create_locked(repo, manifest, approval, common, require_new=False):
    plan = report(repo, manifest)
    ensure(plan["approval"] == approval, "Approval mismatch. Review a fresh plan.")
    # Project launchers must never claim a worktree created since their preview.
    if require_new:
        ensure(all(row["status"] == "pending" for row in plan["tasks"]),
               "Another session claimed this worktree. Review a fresh plan.")
    blocked = [row["id"] for row in plan["tasks"] if row["status"] not in ("pending", "ready")]
    ensure(not blocked, "Check changed or conflicting worktrees for " + ", ".join(blocked)
           + ". Compare the plan with active task declarations.")
    root = Path(plan["repo"])
    folder = container_for(root)
    folder.mkdir(mode=0o700, exist_ok=True)
    for row in plan["tasks"]:
        if row["status"] == "pending":
            ensure(container_for(root) == folder and not os.path.lexists(row["path"]),
                   "Destination changed. Inspect status.")
            ensure(git(root, "rev-parse", "--verify", "refs/heads/" + plan["base"] + "^{commit}")
                   == plan["base_sha"], "Base changed. Inspect status.")
            git(root, "worktree", "add", "--quiet", "--no-guess-remote", "--no-track",
                "-b", row["branch"], row["path"], plan["base_sha"])
            record_scope(common, row, plan["base"], plan["base_sha"])
    final = recheck(plan)
    ensure(all(row["status"] == "ready" for row in final["tasks"]), "Check worktree status")
    return dict(final, mode="create")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mode", choices=["plan", "create", "status", "compare"])
    parser.add_argument("manifest", type=Path)
    parser.add_argument("others", nargs="*", type=Path, help="additional manifests for compare only")
    parser.add_argument("--repo", type=Path, help="local checkout, required except for compare")
    parser.add_argument("--approve", help="use a reviewed SHA-256 to create local branches and worktrees")
    args = parser.parse_args(argv)
    try:
        ensure((args.mode == "create") == (args.approve is not None), "Only create requires --approve")
        if args.mode == "compare":
            paths = [args.manifest, *args.others]
            ensure(args.repo is None and 2 <= len(paths) <= 64, "Compare 2 to 64 manifests without --repo")
            ensure(not any(p.is_symlink() for p in paths), "Use regular local manifests without symlinks")
            result = compare([read_manifest(path) for path in paths])
            print(json.dumps(result, indent=2))
            return 1 if (result["overlapping_pairs"] or result["repeated_task_ids"]
                         or not result["same_base_name"]) else 0
        ensure(args.repo is not None and not args.others, "Use one manifest and supply --repo")
        manifest = read_manifest(args.manifest)
        result = (create(args.repo, manifest, args.approve) if args.mode == "create"
                  else report(args.repo, manifest, args.mode))
    except (ValueError, OSError, KeyError, TypeError, RuntimeError) as err:
        print("Worktrees stopped", ascii(str(err)), file=sys.stderr)
        if args.mode == "create":
            print("Use status to inspect any worktrees already created. No cleanup attempted.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
