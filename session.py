"""Prepare one local worktree and one coordinator for a trusted project."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    if sys.flags.isolated:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
import skills
from tools import worktrees as wt


CLIENTS = {"codex": ("codex",), "claude": ("claude",), "kiro": ("kiro-cli", "--v3")}
CHECKER = ".factory-tools/contract.py"


def check_committed_setup(repo, sha, client):
    """Detect existing tool conflicts before creating a branch or claiming a scope.

    Inspect only the relevant names and Git object IDs at the pinned commit.
    Recheck the actual files after checkout, since filters may alter their bytes.
    """
    sources = {name: name for name in skills.members(client, goal_only=True)}
    sources[CHECKER] = "contract.py"
    strict = {name.rsplit("/", 1)[0] for name in sources if name.endswith("/SKILL.md")}
    if client == "codex":
        strict.add(".agents/skills/factory-goal/agents")
    elif client == "claude":
        sources[".claude/commands/factory-goal.md"] = None
    elif client == "kiro":
        # The regular Kiro agent can also discover an installed Codex skill.
        alternate = ".agents/skills/factory-goal/SKILL.md"
        sources[alternate] = alternate

    directories = {}
    for target, source in sources.items():
        folder = ""
        tree = sha
        parts = target.split("/")
        for index, part in enumerate(parts):
            if folder not in directories:
                rows = wt.git(repo, "ls-tree", "-z", tree)
                entries = {}
                for row in rows.split("\0"):
                    if not row:
                        continue
                    meta, name = row.split("\t", 1)
                    mode, _, oid = meta.split()
                    entries.setdefault(name.casefold(), []).append((name, mode, oid))
                    if folder in strict:
                        prefix = folder + "/" + name
                        wt.ensure(any(p == prefix or p.startswith(prefix + "/") for p in sources),
                                  f"Unexpected committed file in {folder}. Review setup first.")
                directories[folder] = entries
            matches = directories[folder].get(part.casefold(), [])
            if not matches:
                break
            wt.ensure(len(matches) == 1 and matches[0][0] == part, f"Case conflict at {target}")
            _, mode, tree = matches[0]
            if index + 1 < len(parts):
                wt.ensure(mode == "040000", f"Invalid committed directory in {target}")
                folder = "/".join(parts[:index + 1])
                continue
            wt.ensure(source is not None, "Existing Claude command factory-goal. Resolve the conflict first.")
            wt.ensure(mode in ("100644", "100755"), f"Expected an ordinary file at {target}")
            contents = skills.project_content(source)
            raw = b"blob " + str(len(contents)).encode("ascii") + b"\0" + contents
            algorithm = "sha256" if len(sha) == 64 else "sha1"
            expected = hashlib.new(algorithm, raw, usedforsecurity=False).hexdigest()
            wt.ensure(tree == expected, f"Different local tool at {target}. Review it manually.")


def one_project(root, client, name, base=None):
    wt.ensure(client in CLIENTS, "Choose codex, claude or kiro")
    repo = wt.checkout(skills.project(root))
    if base is None:
        ref = wt.git(repo, "symbolic-ref", "HEAD")
        wt.ensure(ref.startswith("refs/heads/"), "Specify a local branch with --base")
        base = ref[len("refs/heads/"):]
    task = dict(id=name, purpose=f"One {client} project session", reads=[], writes=["."])
    manifest = dict(base=base, tasks=[task])
    plan = wt.report(repo, manifest)
    if plan["tasks"][0]["status"] == "pending":
        check_committed_setup(repo, plan["base_sha"], client)
    return manifest, plan


def setup_files(project, client):
    """Never overwrite, shadow or silently use different project instructions."""
    root = skills.project(project)
    additions = skills.plan(root, client, goal_only=True)
    checker = skills.project_content("contract.py")
    found = skills.inspect(root, CHECKER)
    if found is None:
        additions[CHECKER] = checker
    elif found.read_bytes() != checker:
        raise ValueError(f"Different local tool at {CHECKER}. Review it manually.")
    return additions


def prepare(manifest, snapshot, client):
    wt.ensure(snapshot["tasks"][0]["status"] == "pending", "Use an unoccupied project worktree")
    current = wt.create(snapshot["repo"], manifest, snapshot["approval"], require_new=True)
    row = current["tasks"][0]
    target = Path(row["path"])
    wt.ensure(row["writes"] == ["."] and current["base_sha"] == snapshot["base_sha"],
              "The project scope or base changed")
    additions = setup_files(target, client)
    wt.ensure(wt.recheck(current)["tasks"][0]["status"] == "ready", "Worktree changed during setup")
    skills.install(target, additions)
    wt.ensure(not setup_files(target, client), "Missing project tools after setup")
    return target, tuple(additions)


def invocation(client, goal):
    args = list(CLIENTS[client])
    if goal is not None:
        wt.ensure(client != "kiro", "For Kiro omit --goal and send /factory-goal in regular chat")
        wt.ensure(1 <= len(goal.strip()) <= 1200 and goal.isprintable(),
                  "Use a short single-line goal, without control characters")
        wt.ensure(not goal.lstrip().startswith(("/factory-goal", "$factory-goal")),
                  "Give --goal just the request, without the command prefix")
        args.append(("$" if client == "codex" else "/") + "factory-goal " + goal.strip())
    return args


def executable(command, repo):
    binary = shutil.which(command)
    wt.ensure(binary, f"Install {command} or use --prepare and open the folder yourself")
    resolved = Path(binary).resolve(strict=True)
    wt.ensure(not resolved.is_relative_to(repo) and not resolved.is_relative_to(wt.container_for(repo)),
              "Use a client installed outside the target project and worktrees")
    # Keep the original filename for CLI installations that dispatch by name.
    return str(Path(binary).absolute())


def launch(target, args):
    original = Path.cwd()
    try:
        os.chdir(target)
        os.execv(args[0], args)
    finally:
        os.chdir(original)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("project", type=Path, help="Root of a trusted Git checkout")
    cli.add_argument("--client", choices=tuple(CLIENTS), required=True)
    cli.add_argument("--name", default="project", help="Local branch suffix, default project")
    cli.add_argument("--base", help="Local branch, default current branch")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--open", action="store_true", help="Create the worktree and open an interactive client")
    mode.add_argument("--prepare", action="store_true", help="Create the worktree without running a client")
    cli.add_argument("--goal", help="Send a non-sensitive initial request with --open in Codex or Claude Code")
    opts = cli.parse_args(argv)
    if opts.goal is not None and not opts.open:
        cli.error("--goal needs --open. Without --goal enter the request in chat.")
    target = None
    started = False
    try:
        args = invocation(opts.client, opts.goal)
        if opts.open:
            wt.ensure(not any(k in os.environ for k in (
                "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY")),
                "Unset Git directory and index overrides before opening a project")
        manifest, plan = one_project(opts.project, opts.client, opts.name, opts.base)
        row = plan["tasks"][0]
        target = Path(row["path"])
        print("Project", plan["repo"])
        print("Start", plan["base"], plan["base_sha"])
        print("Worktree", target)
        print("Branch", row["branch"], "·", row["status"])
        print("One whole-project session. Uncommitted edits stay in the original folder.")
        print("Setup adds the goal skill and a local model checker if missing.")
        if row["status"] != "pending":
            print("No changes. Check git worktree list and existing Factory scopes. "
                  "Reopen an existing folder directly. Never overwrite another session.", file=sys.stderr)
            return 2
        if not (opts.open or opts.prepare):
            print("Preview only. Use --prepare to create or --open to create and launch.")
            return 0
        if opts.open:
            args[0] = executable(args[0], Path(plan["repo"]))
        started = True
        target, added = prepare(manifest, plan, opts.client)
        if added:
            print("Local setup files. Keep these out of product commits unless the team wants them.")
            for path in added:
                print("  " + path)
        prefix = "$" if opts.client == "codex" else "/"
        if not opts.open:
            print("Open the new worktree in your chosen client.")
        if opts.goal is None:
            print(f"In the main chat send {prefix}factory-goal followed by your request.")
        if opts.open:
            print("Opening one interactive project session. Review any permission requests.", flush=True)
            launch(target, args)
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print("Session stopped", ascii(str(exc)), file=sys.stderr)
        if started:
            print("Inspect git worktree list and", target, "before retrying. No automatic cleanup.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
