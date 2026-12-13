"""Preview or add three manual project skills. Run from a trusted Factory copy."""
import argparse
import os
from pathlib import Path
import re
import stat
import sys


ROOT = Path(__file__).resolve().parent
SPECIALISTS = {"grill": "requirements-coach", "research": "researcher", "design": "design-reviewer"}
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


def members(client):
    # Install each manual invocation policy or agent before its command.
    for name, agent in SPECIALISTS.items():
        if client in ("codex", "all"):
            folder = f".agents/skills/factory-{name}"
            yield folder + "/agents/openai.yaml"
            yield folder + "/SKILL.md"
        if client in ("claude", "all"):
            yield f".claude/agents/factory-{agent}.md"
            yield f".claude/skills/factory-{name}/SKILL.md"
        if client in ("kiro", "all"):
            yield f".kiro/skills/factory-{name}/SKILL.md"
    if client in ("kiro", "all"):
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


def plan(root, client):
    if client in ("claude", "all"):
        for name in SPECIALISTS:
            if inspect(root, f".claude/commands/factory-{name}.md"):
                raise ValueError(f"Existing Claude command factory-{name}. Resolve the conflict first.")
    if client in ("kiro", "all"):
        if inspect(root, ".kiro/agents/factory-guide.md"):
            raise ValueError("Existing Kiro factory-guide agent. Resolve the conflict first.")
        # Kiro CLI also discovers .agents and prefers .kiro when names collide.
        for name in SPECIALISTS:
            relative = f".agents/skills/factory-{name}/SKILL.md"
            found = inspect(root, relative)
            if found:
                original = inspect(ROOT, relative)
                if not original or found.read_bytes() != original.read_bytes():
                    raise ValueError(f"Kiro would shadow a different skill at {relative}")
    additions = {}
    for relative in members(client):
        source = inspect(ROOT, relative)
        if source is None:
            raise ValueError(f"Missing {relative} in the Factory copy")
        content = source.read_bytes()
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
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--install", action="store_true", help="Create missing files. Default is a preview.")
    mode.add_argument("--scope", nargs="+", metavar="PATH", help="Check selected research inputs locally")
    args = cli.parse_args(argv)
    if bool(args.client) == bool(args.scope):
        cli.error("choose --client for setup or --scope for a local input check")
    root = project(args.project)
    if args.scope:
        scope(root, args.scope)
        return
    additions = plan(root, args.client)
    print("Project", ascii(str(root)))
    for name in members(args.client):
        print("ADD " if name in additions else "SAME", name)
    if args.install:
        install(root, additions)
        print(f"Added {len(additions)} files. Reopen your client in this project.")
    else:
        print("Preview only. Repeat with --install to add missing files.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit("Setup stopped. " + ascii(str(exc)))
