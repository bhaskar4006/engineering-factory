"""Preview, install or verify planning skills, chat proposals or a project goal coordinator."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys


ROOT = Path(__file__).resolve().parent
SPECIALISTS = {"grill": "requirements-coach", "research": "researcher", "design": "design-reviewer"}
# Portable factory-build must never inherit a Factory run's file-writing instructions or agent.
PROJECT_SOURCES = {
    ".agents/skills/factory-build/SKILL.md": "portable/codex-build.md",
    ".claude/skills/factory-build/SKILL.md": "portable/claude-build.md",
    ".claude/agents/factory-project-builder.md": "portable/factory-project-builder.md",
    ".kiro/skills/factory-build/SKILL.md": "portable/kiro-build.md",
}
PATH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*")
LIMIT = 24 * 1024


def project(path):
    root = Path(path)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Choose an existing, trusted project directory without a link.")
    root = root.resolve(strict=True)
    if root in (Path.home().resolve(), Path(root.anchor)) or any(
            p.casefold() in {".git", ".agents", ".codex", ".claude", ".kiro"} for p in root.parts):
        raise ValueError("Choose an application folder. Home, filesystem root and tool settings are excluded.")
    return root


def specialists(with_build, with_goal=False, goal_only=False):
    """Map commands to Claude workers. The coordinator runs in the main session."""
    if goal_only and (with_build or with_goal):
        raise ValueError("--goal-only cannot be combined with --with-build or --with-goal")
    selected = {} if goal_only else SPECIALISTS.copy()
    if with_build:
        selected["build"] = "project-builder"
    if with_goal or goal_only:
        selected["goal"] = None
    return selected


def members(client, with_build=False, *, with_goal=False, goal_only=False):
    # Install each manual invocation policy or agent before its command.
    for name, agent in specialists(with_build, with_goal, goal_only).items():
        if client in ("codex", "all"):
            folder = f".agents/skills/factory-{name}"
            yield folder + "/agents/openai.yaml"
            yield folder + "/SKILL.md"
        if client in ("claude", "all"):
            if agent is not None:
                yield f".claude/agents/factory-{agent}.md"
            yield f".claude/skills/factory-{name}/SKILL.md"
        if client in ("kiro", "all"):
            yield f".kiro/skills/factory-{name}/SKILL.md"
    if client in ("kiro", "all") and not goal_only:
        yield ".kiro/agents/factory-guide.json"


def inspect(root, relative):
    """Preflight existing components without following project links."""
    current = root
    for i, part in enumerate(relative.split("/")):
        entries = [e.name for e in current.iterdir() if e.name.casefold() == part.casefold()]
        if not entries:
            return None
        if entries != [part]:
            raise ValueError(f"Case conflict at {relative}")
        current /= part
        status = current.lstat()
        if i < relative.count("/"):
            if not stat.S_ISDIR(status.st_mode):
                raise ValueError(f"Expected an ordinary directory in {relative}")
        elif not stat.S_ISREG(status.st_mode) or status.st_nlink != 1 or status.st_size > LIMIT:
            raise ValueError(f"Use one regular, unlinked file of at most 24 KiB at {relative}")
    return current


def project_content(relative):
    source = inspect(ROOT, PROJECT_SOURCES.get(relative, relative))
    if source is None:
        raise ValueError(f"Missing source for {relative} in the Factory copy")
    return source.read_bytes()


def plan(root, client, with_build=False, *, with_goal=False, goal_only=False):
    selected = specialists(with_build, with_goal, goal_only)
    if client in ("claude", "all"):
        for name in selected:
            if inspect(root, f".claude/commands/factory-{name}.md"):
                raise ValueError(f"Existing Claude command factory-{name}. Resolve the conflict first.")
    if client in ("kiro", "all"):
        if not goal_only and inspect(root, ".kiro/agents/factory-guide.md"):
            raise ValueError("Existing Kiro factory-guide agent. Resolve the conflict first.")
        # Kiro CLI also discovers .agents and prefers .kiro when names collide.
        for name in selected:
            relative = f".agents/skills/factory-{name}/SKILL.md"
            found = inspect(root, relative)
            if found and found.read_bytes() != project_content(relative):
                raise ValueError(f"Kiro would shadow a different skill at {relative}")
    additions = {}
    for relative in members(client, with_build, with_goal=with_goal, goal_only=goal_only):
        content = project_content(relative)
        target = inspect(root, relative)
        if relative.endswith("/SKILL.md"):
            folder = (root / relative).parent
            allowed = {"SKILL.md", "agents"} if relative.startswith(".agents/") else {"SKILL.md"}
            if folder.is_dir() and any(p.name not in allowed for p in folder.iterdir()):
                raise ValueError(f"Other files in {folder.name}. Review the existing skill first.")
            if "agents" in allowed and (folder / "agents").is_dir() and any(
                    p.name != "openai.yaml" for p in (folder / "agents").iterdir()):
                raise ValueError(f"Other agent configuration in {folder.name}.")
        if target is None:
            additions[relative] = content
        elif target.read_bytes() != content:
            raise ValueError(f"Different local file at {relative}. Review it manually.")
    return additions


def install(root, additions):
    """Create only new files. A stable local tree is required during setup."""
    created, folders = [], []
    try:
        for relative, content in additions.items():
            path = root / relative
            current = root
            for part in Path(relative).parts[:-1]:
                current /= part
                try:
                    current.mkdir(mode=0o700)
                    folders.append(current)
                except FileExistsError:
                    if not stat.S_ISDIR(current.lstat().st_mode):
                        raise ValueError(f"Invalid directory in {relative}")
            with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as file:
                created.append(path)
                file.write(content)
    except BaseException:
        # A changed or nonempty directory is never removed recursively.
        for path in reversed(created):
            path.unlink(missing_ok=True)
        for directory in reversed(folders):
            try:
                directory.rmdir()
            except OSError:
                pass
        raise


def scope(root, paths):
    """Optional name, size and text check. Content classification belongs to the operator."""
    if len(paths) > 3 or not paths or len({s.casefold() for s in paths}) != len(paths):
        raise ValueError("Choose one to three distinct files.")
    for name in paths:
        if not PATH.fullmatch(name) or re.search(
                r"(^|[./_-])(env|secrets?|credentials?|passwords?|tokens?|private|keys?|pem|p12|"
                r"jks|pfx|logs?|dump|tfstate|tfvars|kubeconfig|id_rsa|id_ed25519)([./_-]|$)", name, re.I):
            raise ValueError("Use ordinary relative paths to reviewed, non-sensitive source or tests.")
    selected = [inspect(root, name) for name in paths]
    if any(f is None for f in selected):
        raise ValueError("A selected path is missing. Check the project root and spelling.")
    for path in selected:
        body = path.read_bytes()
        if not body.strip() or b"\x00" in body or len(body) > LIMIT:
            raise ValueError("Choose small, nonempty, UTF-8 text files.")
        try:
            body.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("Choose UTF-8 text files.") from None
    print("Local path and text checks passed. Review contents and model permissions yourself.")
    print("files", *paths, "-- YOUR QUESTION")


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("project", type=Path, help="Trusted local application root")
    cli.add_argument("--client", choices=("codex", "claude", "kiro", "all"),
                     help="Choose a project client to preview or install")
    cli.add_argument("--with-build", action="store_true",
                     help="Include factory-build proposals for selected files in chat only")
    cli.add_argument("--with-goal", action="store_true",
                     help="Include factory-goal alongside the three planning skills")
    cli.add_argument("--goal-only", action="store_true",
                     help="Select only factory-goal, leaving existing planning skills alone")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--install", action="store_true", help="Create missing files. Default is a preview.")
    mode.add_argument("--check", action="store_true",
                      help="Verify selected files without writing. Exit 1 for missing or conflicting files.")
    cli.add_argument("--json", action="store_true", help="Return one setup result as JSON")
    mode.add_argument("--scope", nargs="+", metavar="PATH", help="Check selected research or build inputs locally")
    args = cli.parse_args(argv)
    if bool(args.client) == bool(args.scope):
        cli.error("choose --client for setup or --scope for a local input check")
    if not args.client and (args.with_build or args.with_goal or args.goal_only):
        cli.error("skill selection requires --client")
    if args.goal_only and (args.with_build or args.with_goal):
        cli.error("--goal-only cannot be combined with --with-build or --with-goal")
    if args.scope:
        if args.json:
            cli.error("--json requires a setup command with --client")
        scope(project(args.project), args.scope)
        return

    action = "install" if args.install else "check" if args.check else "preview"
    result = dict(schema=1, action=action, client=args.client)
    selection = dict(with_build=args.with_build, with_goal=args.with_goal, goal_only=args.goal_only)
    try:
        root = project(args.project)
        additions = plan(root, args.client, **selection)
        if args.install:
            install(root, additions)
            # The same conflict and content checks apply after writing and on later checks.
            if plan(root, args.client, **selection):
                raise ValueError("Incomplete setup after installation. Check the project before retrying.")
    except (OSError, ValueError, RuntimeError) as exc:
        if not args.json:
            raise
        print(json.dumps(dict(result, status="blocked", error=str(exc))))
        return 1

    names = list(members(args.client, **selection))
    missing = list(additions) if not args.install else []
    added = list(additions) if args.install else []
    status = "ready"
    if missing:
        status = "missing" if args.check else "planned"
    if args.json:
        print(json.dumps(dict(result, status=status, project=str(root), files=names,
                              missing=missing, added=added)))
        return int(args.check and bool(missing))

    print("Project", ascii(str(root)))
    if args.with_goal or args.goal_only:
        print("When explicitly invoked, factory-goal can delegate research, edit and test locally "
              "within client permissions. Setup starts no session.")
    for name in names:
        label = "MISSING" if args.check else "ADD "
        print(label if name in additions else "SAME", name)
    if args.check:
        print(f"Missing {len(missing)} files." if missing else "Verified all selected files.")
        return int(bool(missing))
    if args.install:
        print(f"Added {len(additions)} files. Reopen your client in this project.")
        if args.with_goal or args.goal_only:
            if args.client in ("codex", "all"):
                print("In Codex chat, enter $factory-goal followed by your goal.")
            if args.client in ("claude", "kiro", "all"):
                client = {"claude": "Claude Code", "kiro": "Kiro", "all": "Claude Code or Kiro"}[args.client]
                print(f"In the main {client} chat, enter /factory-goal followed by your goal.")
    else:
        print("Preview only. Repeat with --install to add missing files.")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit("Setup stopped. " + ascii(str(exc)))
