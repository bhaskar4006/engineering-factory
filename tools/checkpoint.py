#!/usr/bin/env python3
"""Checkpoint hooks for long-running work: remind, re-inject, verify.

State lives in ``.factory/`` inside the user's project (opt-in: every
command is a silent no-op when the directory does not exist):

- ``features.json`` / ``progress.md`` — the long-running loop files
  (see docs/long-running.md), written by the agent.
- ``checkpoint.md`` — bounded handoff brief, overwritten each
  checkpoint, written by the agent.
- ``checkpoint.json`` — machine sidecar written by ``stamp`` only.
- ``.nudge-state`` — Stop-nudge loop guard, written by ``nudge``.

Hooks cannot write a good checkpoint; only the agent knows what it
did. This script does three deterministic jobs: remind when the
checkpoint is stale, re-inject it after compaction or at session
start (bounded), and verify freshness mechanically so a stale
handoff is labelled stale instead of silently trusted.

Safety: stdlib only, no network, no git writes, never commits,
pushes, or edits feature state. Writes only under ``.factory/``
(init templates, stamp sidecar, nudge state, optional debug log).
Hook mode always exits 0 and fails open: on any error it prints
nothing.

Usage:
    checkpoint.py init [--dir .factory]
    checkpoint.py status [--dir .factory]
    checkpoint.py emit [--max-chars 2800] [--format plain|claude|codex|kiro]
    checkpoint.py steer
    checkpoint.py nudge --event stop|prompt
    checkpoint.py stamp
    checkpoint.py install --client claude|codex|kiro [--apply]
    checkpoint.py hook --client claude|codex|kiro --event <Event>

Exit codes (non-hook commands): 0 ok/fresh, 1 stale or refused,
2 no .factory directory (hooks treat as silent no-op).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_DIR = ".factory"
CHECKPOINT_MAX_CHARS = 4000
EMIT_DEFAULT_MAX_CHARS = 2800
STEER_MAX_CHARS = 2000
STALE_AGE_SECONDS = 4 * 3600
NUDGE_MIN_INTERVAL_SECONDS = 30 * 60

FEATURES_TEMPLATE = {
    "goal": "One line: what done looks like",
    "features": [
        {
            "id": "F1",
            "description": "First feature, described as observable behavior",
            "check": "command that proves it",
            "passes": False,
        }
    ],
}

PROGRESS_TEMPLATE = """# Progress

One entry per session: what was attempted, what now passes, what broke,
and the concrete next step (file, check, first command).
"""

CHECKPOINT_TEMPLATE = """# Checkpoint
Updated: <ISO timestamp> · Session: <short id or date> · Branch: <git branch>
Goal: <one line>
Now: <current feature id + state, one line>
Done since last checkpoint:
- <max 5 bullets>
Decisions:
- <decision + reason, only costly-to-undo, max 5>
Dead ends:
- <max 3 bullets>
Next: <file, check, first command — concrete>
Watch out:
- <risks/blockers, max 3>

Keep this file under 4,000 characters. Never paste secrets, tokens,
or credentials here: it is committed with the feature.
"""

# Secret shapes redacted from emit output. A seatbelt, not a guarantee:
# the template warning is the real control.
SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._-]{12,}"),
    re.compile(r"(?i)\b(password|passwd|api[_-]?key|secret|token)\s*[:=]\s*\S+"),
]


def redact(text: str) -> tuple[str, int]:
    count = 0
    for pattern in SECRET_PATTERNS:
        text, n = pattern.subn("[REDACTED]", text)
        count += n
    return text, count


def resolve_factory_dir(project: Path, name: str) -> Path | None:
    """Resolve the state dir, refusing paths that escape the project."""
    candidate = (project / name).resolve()
    try:
        candidate.relative_to(project.resolve())
    except ValueError:
        return None
    return candidate


def git(project: Path, *args: str) -> str | None:
    """Read-only git query; None when git or the repo is unavailable."""
    try:
        result = subprocess.run(
            ["git", "-C", str(project), *args],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def load_features(factory: Path) -> dict | None:
    try:
        data = json.loads((factory / "features.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def feature_summary(factory: Path) -> tuple[int, int, str | None]:
    """(passing, total, next failing feature id)."""
    data = load_features(factory)
    if not data:
        return 0, 0, None
    features = data.get("features") or []
    passing = sum(1 for f in features if isinstance(f, dict) and f.get("passes"))
    nxt = next(
        (f.get("id") for f in features if isinstance(f, dict) and not f.get("passes")),
        None,
    )
    return passing, len(features), nxt


def load_sidecar(factory: Path) -> dict | None:
    try:
        data = json.loads((factory / "checkpoint.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def checkpoint_text(factory: Path) -> str:
    try:
        return (factory / "checkpoint.md").read_text(encoding="utf-8")
    except OSError:
        return ""


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def staleness(project: Path, factory: Path, now: float) -> tuple[bool, str]:
    """(is_stale, reason). Mechanical checks only; never trusts content."""
    sidecar = load_sidecar(factory)
    if sidecar is None:
        return True, "no stamp yet (run: checkpoint.py stamp after writing checkpoint.md)"
    if sidecar.get("content_hash") != content_hash(checkpoint_text(factory)):
        return True, "checkpoint.md changed since last stamp"
    updated_at = sidecar.get("updated_at")
    if isinstance(updated_at, (int, float)) and now - updated_at > STALE_AGE_SECONDS:
        return True, f"checkpoint is over {STALE_AGE_SECONDS // 3600}h old"
    head = git(project, "rev-parse", "HEAD")
    if head and sidecar.get("git_head") and head != sidecar["git_head"]:
        dirty = git(project, "status", "--porcelain")
        if dirty:
            return True, "HEAD moved since stamp and the tree has uncommitted changes"
        last_commit = git(project, "log", "-1", "--format=%ct")
        if (
            last_commit
            and isinstance(updated_at, (int, float))
            and int(last_commit) >= int(updated_at)
        ):
            return True, "commits landed after the checkpoint was stamped"
    return False, "fresh"


def cmd_init(project: Path, factory: Path) -> int:
    factory.mkdir(parents=True, exist_ok=True)
    templates = {
        "features.json": json.dumps(FEATURES_TEMPLATE, indent=2) + "\n",
        "progress.md": PROGRESS_TEMPLATE,
        "checkpoint.md": CHECKPOINT_TEMPLATE,
        ".gitignore": "checkpoint.json\n.nudge-state\nhook.log\n",
    }
    created, kept = [], []
    for name, text in templates.items():
        path = factory / name
        if path.exists():
            kept.append(name)
        else:
            path.write_text(text, encoding="utf-8")
            created.append(name)
    print(f"created: {', '.join(created) or 'none'}")
    if kept:
        print(f"kept existing: {', '.join(kept)}")
    print("Next: write the feature list, review it, then checkpoint.py stamp")
    return 0


def cmd_status(project: Path, factory: Path, now: float) -> int:
    passing, total, nxt = feature_summary(factory)
    stale, reason = staleness(project, factory, now)
    sidecar = load_sidecar(factory)
    age = ""
    if sidecar and isinstance(sidecar.get("updated_at"), (int, float)):
        age = f", stamped {int(now - sidecar['updated_at'])}s ago"
    print(f"features: {passing}/{total} passing, next: {nxt or 'none'}")
    print(f"checkpoint: {'STALE' if stale else 'fresh'} ({reason}){age}")
    return 1 if stale else 0


def truncate_middle(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    marker = "\n[... elided; full text in .factory/checkpoint.md ...]\n"
    keep = max_chars - len(marker)
    head = keep * 2 // 3
    tail = keep - head
    return text[:head] + marker + text[-tail:]


def emit_text(project: Path, factory: Path, now: float, max_chars: int) -> str:
    passing, total, nxt = feature_summary(factory)
    stale, reason = staleness(project, factory, now)
    lines = [
        "Long-running checkpoint (.factory/checkpoint.md). "
        "State lives in files; verify against git log and progress.md.",
        f"Features: {passing}/{total} passing; next: {nxt or 'none'}.",
    ]
    if stale:
        lines.append(
            f"CHECKPOINT STALE: {reason}. Verify against git log and "
            "progress.md before trusting Next."
        )
    body = checkpoint_text(factory).strip()
    if body:
        lines.append(body)
    text, redactions = redact("\n".join(lines))
    if redactions:
        text += f"\n[{redactions} secret-shaped value(s) redacted from checkpoint]"
    return truncate_middle(text, max_chars)


def wrap_additional_context(event: str, text: str) -> str:
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": event,
                "additionalContext": text,
            }
        }
    )


def cmd_emit(project: Path, factory: Path, now: float, args) -> int:
    text = emit_text(project, factory, now, args.max_chars)
    if args.format in ("claude", "codex"):
        print(wrap_additional_context("SessionStart", text))
    else:  # plain, kiro: stdout is injected as-is
        print(text)
    return 0


def steer_text(factory: Path) -> str:
    keep = []
    for line in checkpoint_text(factory).splitlines():
        stripped = line.strip()
        if stripped.startswith(("Goal:", "Now:", "Next:", "Watch out:")):
            keep.append(stripped)
    text = (
        "Compaction summary instructions: preserve the goal, current "
        "feature, decisions with their reasons, dead ends, and the exact "
        "next step. The checkpoint file .factory/checkpoint.md is the "
        "source of truth and will be re-injected after compaction; drop "
        "tool-output detail and file contents already on disk."
    )
    if keep:
        text += "\nFrom the checkpoint, verbatim:\n" + "\n".join(keep)
    text, _ = redact(text)
    return text[:STEER_MAX_CHARS]


def cmd_steer(factory: Path) -> int:
    print(steer_text(factory))
    return 0


def nudge_decision(project: Path, factory: Path, now: float) -> str | None:
    """Reminder text if a nudge is due, else None. Records the nudge.

    Loop guard: the same (content_hash, git_head) state never nudges
    twice, and nudges are at most one per NUDGE_MIN_INTERVAL_SECONDS.
    """
    stale, reason = staleness(project, factory, now)
    if not stale:
        return None
    state_path = factory / ".nudge-state"
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    key = f"{content_hash(checkpoint_text(factory))}:{git(project, 'rev-parse', 'HEAD') or ''}"
    if state.get("key") == key:
        return None
    if now - float(state.get("at", 0)) < NUDGE_MIN_INTERVAL_SECONDS:
        return None
    try:
        state_path.write_text(json.dumps({"key": key, "at": now}), encoding="utf-8")
    except OSError:
        return None  # cannot record the guard: stay silent rather than loop
    return (
        f"Checkpoint is stale ({reason}). Before ending, update "
        ".factory/checkpoint.md and progress.md, flip passes only for "
        "features whose check passed, then run: "
        "python3 tools/checkpoint.py stamp. Do not commit unless the "
        "feature is done and the user asked for the long-running loop."
    )


def cmd_nudge(project: Path, factory: Path, now: float) -> int:
    text = nudge_decision(project, factory, now)
    if text:
        print(text)
    return 0


def cmd_stamp(project: Path, factory: Path, now: float) -> int:
    passing, total, nxt = feature_summary(factory)
    sidecar = {
        "updated_at": now,
        "git_head": git(project, "rev-parse", "HEAD"),
        "branch": git(project, "rev-parse", "--abbrev-ref", "HEAD"),
        "features_passing": passing,
        "features_total": total,
        "next_feature": nxt,
        "content_hash": content_hash(checkpoint_text(factory)),
    }
    (factory / "checkpoint.json").write_text(
        json.dumps(sidecar, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"stamped: {passing}/{total} passing, next {nxt or 'none'}, "
        f"branch {sidecar['branch'] or 'unknown'}"
    )
    return 0


HOOK_COMMAND = "python3 tools/checkpoint.py hook --client {client} --event {event}"


def install_plan(client: str) -> tuple[str, dict]:
    """(relative path, config) for per-project hook wiring."""
    if client == "claude":
        hooks = {
            "SessionStart": [
                {
                    "matcher": "startup|resume|compact",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "python3",
                            "args": [
                                "tools/checkpoint.py",
                                "hook",
                                "--client",
                                "claude",
                                "--event",
                                "SessionStart",
                            ],
                            "timeout": 10,
                        }
                    ],
                }
            ],
            "PreCompact": [
                {
                    "matcher": "manual|auto",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "python3",
                            "args": [
                                "tools/checkpoint.py",
                                "hook",
                                "--client",
                                "claude",
                                "--event",
                                "PreCompact",
                            ],
                            "timeout": 10,
                        }
                    ],
                }
            ],
            "Stop": [
                {
                    "hooks": [
                        {
                            "type": "command",
                            "command": "python3",
                            "args": [
                                "tools/checkpoint.py",
                                "hook",
                                "--client",
                                "claude",
                                "--event",
                                "Stop",
                            ],
                            "timeout": 10,
                        }
                    ]
                }
            ],
        }
        return ".claude/settings.json", {"hooks": hooks}
    if client == "codex":
        hooks = {
            "SessionStart": [
                {
                    "matcher": "startup|resume|compact",
                    "hooks": [
                        {
                            "type": "command",
                            "command": HOOK_COMMAND.format(
                                client="codex", event="SessionStart"
                            ),
                            "additionalContextLimit": 1500,
                        }
                    ],
                }
            ],
            "PreCompact": [
                {
                    "matcher": "manual|auto",
                    "hooks": [
                        {
                            "type": "command",
                            "command": HOOK_COMMAND.format(
                                client="codex", event="PreCompact"
                            ),
                        }
                    ],
                }
            ],
            # Stop nudge off in v1 for Codex (continuation semantics +
            # trust-review UX); see docs/long-running.md.
        }
        return ".codex/hooks.json", {"hooks": hooks}
    hooks = [
        {
            "name": f"factory-checkpoint-{event.lower()}",
            "trigger": event,
            "action": {
                "type": "command",
                "command": HOOK_COMMAND.format(client="kiro", event=event),
            },
        }
        for event in ("SessionStart", "PreCompact", "PostCompact", "Stop")
    ]
    return ".kiro/hooks/factory-checkpoint.json", {"version": "v1", "hooks": hooks}


def cmd_install(project: Path, client: str, apply: bool) -> int:
    rel, config = install_plan(client)
    target = project / rel
    rendered = json.dumps(config, indent=2) + "\n"
    if target.exists():
        try:
            existing = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            existing = None
        if existing is not None and "checkpoint.py" in json.dumps(existing):
            print(f"{rel}: factory checkpoint hooks already present; nothing to do")
            return 0
        if client == "claude" and isinstance(existing, dict):
            merged = dict(existing)
            merged_hooks = dict(merged.get("hooks") or {})
            for event, entries in config["hooks"].items():
                merged_hooks.setdefault(event, []).extend(entries)
            merged["hooks"] = merged_hooks
            rendered = json.dumps(merged, indent=2) + "\n"
        elif existing is not None:
            print(f"{rel}: exists without factory hooks; refusing to clobber.")
            print("Merge this in manually:\n" + rendered)
            return 1
    if not apply:
        print(f"preview: would write {rel}:\n{rendered}")
        print("Re-run with --apply to write it (existing file is backed up).")
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        backup = target.with_suffix(target.suffix + ".bak")
        backup.write_text(target.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"backed up existing file to {backup.relative_to(project)}")
    target.write_text(rendered, encoding="utf-8")
    print(f"wrote {rel}")
    if client == "codex":
        print("Codex: review and trust the hooks via /hooks before they run.")
    return 0


def hook_output(
    client: str, event: str, project: Path, factory: Path, now: float, payload: dict
) -> str:
    """Client-correct hook stdout; empty string means stay silent."""
    source = str(payload.get("source") or payload.get("trigger") or "")
    if event == "SessionStart":
        if source == "clear":
            return ""  # clear means clean slate
        text = emit_text(project, factory, now, EMIT_DEFAULT_MAX_CHARS)
        if client in ("claude", "codex"):
            return wrap_additional_context("SessionStart", text)
        return text
    if event == "PostCompact":  # Kiro re-injection point
        return emit_text(project, factory, now, EMIT_DEFAULT_MAX_CHARS)
    if event == "PreCompact":
        if client == "codex":
            stale, reason = staleness(project, factory, now)
            if stale:
                return json.dumps(
                    {
                        "systemMessage": (
                            f"Checkpoint stale before compaction ({reason}). "
                            "The checkpoint file will be re-injected after; "
                            "update it soon."
                        )
                    }
                )
            return ""
        return steer_text(factory)
    if event == "Stop":
        if client == "codex":
            return ""  # off in v1
        if payload.get("stop_hook_active"):
            return ""  # already continuing from a stop hook; never chain
        text = nudge_decision(project, factory, now)
        if not text:
            return ""
        if client == "claude":
            return wrap_additional_context("Stop", text)
        return text
    return ""


def cmd_hook(project: Path, factory: Path | None, client: str, event: str) -> int:
    """Always exit 0, fail open, silent without .factory/."""
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
        if factory is None or not factory.is_dir():
            return 0
        output = hook_output(client, event, project, factory, time.time(), payload)
        if output:
            print(output)
    except Exception as exc:  # fail open: a broken hook must not block a session
        if os.environ.get("FACTORY_HOOK_DEBUG") == "1" and factory is not None:
            try:
                with open(factory / "hook.log", "a", encoding="utf-8") as log:
                    log.write(f"{event} {client}: {exc!r}\n")
            except OSError:
                pass
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", default=".", help="project root (default: cwd)")
    parser.add_argument("--dir", default=DEFAULT_DIR, help="state dir name")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    sub.add_parser("status")
    emit = sub.add_parser("emit")
    emit.add_argument("--max-chars", type=int, default=EMIT_DEFAULT_MAX_CHARS)
    emit.add_argument(
        "--format", choices=("plain", "claude", "codex", "kiro"), default="plain"
    )
    sub.add_parser("steer")
    nudge = sub.add_parser("nudge")
    nudge.add_argument("--event", choices=("stop", "prompt"), default="stop")
    sub.add_parser("stamp")
    install = sub.add_parser("install")
    install.add_argument("--client", choices=("claude", "codex", "kiro"), required=True)
    install.add_argument("--apply", action="store_true")
    hook = sub.add_parser("hook")
    hook.add_argument("--client", choices=("claude", "codex", "kiro"), required=True)
    hook.add_argument("--event", required=True)
    args = parser.parse_args(argv)

    project = Path(args.project).resolve()
    factory = resolve_factory_dir(project, args.dir)

    if args.command == "hook":
        return cmd_hook(project, factory, args.client, args.event)
    if factory is None:
        print(f"refusing state dir outside project: {args.dir}", file=sys.stderr)
        return 1
    if args.command == "install":
        return cmd_install(project, args.client, args.apply)
    if args.command == "init":
        return cmd_init(project, factory)
    if not factory.is_dir():
        print(f"no {args.dir}/ here; run checkpoint.py init to opt in")
        return 2
    now = time.time()
    if args.command == "status":
        return cmd_status(project, factory, now)
    if args.command == "emit":
        return cmd_emit(project, factory, now, args)
    if args.command == "steer":
        return cmd_steer(factory)
    if args.command == "nudge":
        return cmd_nudge(project, factory, now)
    if args.command == "stamp":
        return cmd_stamp(project, factory, now)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
