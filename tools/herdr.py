"""Preview local terminal tabs or open them in an existing, named Herdr session."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import worktrees


OPERATIONS = {
    "workspace_list": ("workspace", "list"),
    "workspace_created": ("workspace", "create"),
    "tab_created": ("tab", "create"),
    "tab_info": ("tab", "rename"),
    "tab_list": ("tab", "list"),
    "pane_list": ("pane", "list"),
}


def preview(snapshot, session="factory"):
    """Rebuild all paths and roles from a validated Git worktree report, never shell text."""
    if not (isinstance(session, str) and session not in (".", "..")
            and re.fullmatch(r"[a-zA-Z0-9_.][a-zA-Z0-9_.-]{0,63}", session)):
        raise ValueError("Use a local session name with letters, digits, dots, underscores or hyphens.")
    checked = worktrees.recheck(snapshot)
    root = checked["repo"]
    tabs = [dict(label="Research", cwd=root, purpose="Compare alternatives and record a decision.")]
    for task in checked["tasks"]:
        role = "Build" if task["writes"] else "Inspect"
        tabs.append(dict(label=f"{role} {task['id']}", cwd=task["path"], branch=task["branch"],
                         purpose=task["purpose"], status=task["status"]))
    tabs.extend([
        dict(label="Review", cwd=root, purpose="Check each diff against the agreed scope and tests."),
        dict(label="Observe", cwd=root, purpose="Inspect pipeline results and the staging journey."),
    ])
    workspace = f"Factory {Path(root).name[:32]} {checked['approval'][:10]}"
    # Readiness may change between plan and create. All immutable scope, locations
    # and the target session are bound to this approval.
    layout = dict(schema=1, session=session, workspace=workspace, source=checked["approval"],
                  tabs=[(t["label"], t["cwd"]) for t in tabs])
    digest = hashlib.sha256(json.dumps(layout, sort_keys=True).encode()).hexdigest()
    return dict(mode="preview", session=session, workspace=workspace, tabs=tabs,
                base=checked["base"], base_sha=checked["base_sha"], approval=digest,
                ready=all(t["status"] == "ready" for t in checked["tasks"]))


def _check(condition):
    if not condition:
        raise RuntimeError("Unexpected Herdr layout. Inspect the local session before retrying.")


def _invoke(binary, session, expected, *args):
    # Explicit local session takes priority over inherited socket overrides.
    # No machine selector, startup, plugin, script or terminal input operations.
    _check(OPERATIONS.get(expected) == args[:2])
    env = {k: v for k, v in os.environ.items() if k in (
        "HOME", "PATH", "USER", "LANG", "LC_ALL", "TERM", "TMPDIR",
        "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR",
    )}
    try:
        response = subprocess.run(
            [binary, "--session", session, *args], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
            timeout=12, encoding="utf-8",
        )
        if response.returncode:
            raise RuntimeError(
                f"Herdr {' '.join(args[:2])} failed. Check that local session {session} is running."
            )
        data = json.loads(response.stdout, object_pairs_hook=worktrees.unique)
        _check(isinstance(data, dict) and "error" not in data and data["result"]["type"] == expected)
        return data["result"]
    except (subprocess.SubprocessError, TypeError, ValueError, KeyError, OSError):
        raise RuntimeError("Could not verify a Herdr response. Check your local session and CLI.") from None


def _workspace_id(value):
    _check(isinstance(value, str) and re.fullmatch(r"w[1-9][0-9]*", value))
    return value


def _tab_id(tab, workspace):
    ident = tab["tab_id"]
    _check(tab["workspace_id"] == workspace and isinstance(ident, str)
           and re.fullmatch(workspace + r":t[1-9][0-9]*", ident))
    return ident


def _verify_pane(pane, workspace, tab_id, expected):
    _check(pane["workspace_id"] == workspace and pane["tab_id"] == tab_id)
    _check(pane["cwd"] == expected and pane.get("foreground_cwd") in (None, expected))


def _verify_workspace(call, workspace, plan):
    """Read only structural metadata, never terminal contents."""
    tabs = call("tab_list", "tab", "list", "--workspace", workspace)["tabs"]
    panes = call("pane_list", "pane", "list", "--workspace", workspace)["panes"]
    locations = {tab["label"]: tab["cwd"] for tab in plan["tabs"]}
    _check(len(tabs) == len(panes) == len(locations))
    ids = {_tab_id(t, workspace): t["label"] for t in tabs}
    _check(set(ids.values()) == set(locations) and {p["tab_id"] for p in panes} == set(ids))
    for pane in panes:
        ident = pane["tab_id"]
        _verify_pane(pane, workspace, ident, locations[ids[ident]])


def _create(call, plan):
    first, *others = plan["tabs"]
    response = call("workspace_created", "workspace", "create", "--cwd", first["cwd"],
                    "--label", plan["workspace"], "--no-focus")
    workspace = _workspace_id(response["workspace"]["workspace_id"])
    _check(response["workspace"]["label"] == plan["workspace"])
    # New workspaces start with one shell. Give it a role rather than creating a stray tab.
    tab = _tab_id(response["tab"], workspace)
    _verify_pane(response["root_pane"], workspace, tab, first["cwd"])
    renamed = call("tab_info", "tab", "rename", tab, first["label"])["tab"]
    _check(_tab_id(renamed, workspace) == tab and renamed["label"] == first["label"])
    for item in others:
        response = call("tab_created", "tab", "create", "--workspace", workspace,
                        "--cwd", item["cwd"], "--label", item["label"], "--no-focus")
        tab = _tab_id(response["tab"], workspace)
        _check(response["tab"]["label"] == item["label"])
        _verify_pane(response["root_pane"], workspace, tab, item["cwd"])
    return workspace


def open_layout(snapshot, session, approval):
    plan = preview(snapshot, session)
    if not approval or approval != plan["approval"]:
        raise ValueError("Use the tab approval from a preview of this plan and session.")
    if not plan["ready"]:
        raise ValueError("All task worktrees must be ready. Check tools/worktrees.py status before opening.")
    binary = shutil.which("herdr")
    if not binary or not Path(binary).is_absolute():
        raise RuntimeError("Herdr is unavailable. Use the preview directories in ordinary terminal tabs.")

    def call(expected, *args):
        return _invoke(binary, session, expected, *args)

    try:
        current = call("workspace_list", "workspace", "list")["workspaces"]
        _check(isinstance(current, list))
        matches = [row for row in current if row.get("label") == plan["workspace"]]
        _check(len(matches) <= 1)
        if matches:
            workspace = _workspace_id(matches[0]["workspace_id"])
        else:
            # Refresh Git state after the potentially slow CLI preflight.
            if preview(snapshot, session) != plan:
                raise ValueError("The worktrees changed. Preview again.")
            workspace = _create(call, plan)
        _verify_workspace(call, workspace, plan)
    except (TypeError, KeyError, AttributeError):
        raise RuntimeError("Incomplete Herdr response. Inspect the session before retrying.") from None
    return dict(plan, mode="existing" if matches else "opened", workspace_id=workspace)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("mode", choices=["preview", "open"])
    parser.add_argument("report", type=Path, help="JSON output from tools/worktrees.py plan, create or status")
    parser.add_argument("--session", default="factory", help="Local named session (default factory)")
    parser.add_argument("--approve", help="Tab approval digest from preview, required for open")
    parser.add_argument("--json", action="store_true", help="Print the verified layout as JSON")
    args = parser.parse_args(argv)
    try:
        if (args.mode == "open") != (args.approve is not None):
            raise ValueError("Only open requires --approve.")
        if not args.report.is_file() or args.report.stat().st_size > 1024 * 1024:
            raise ValueError("Choose a local tools/worktrees.py JSON report of at most 1 MiB.")
        snapshot = json.loads(args.report.read_text(encoding="utf-8"), object_pairs_hook=worktrees.unique)
        result = (preview(snapshot, args.session) if args.mode == "preview"
                  else open_layout(snapshot, args.session, args.approve))
    except (ValueError, OSError, RuntimeError, KeyError, TypeError) as exc:
        print("Tabs stopped.", ascii(str(exc)), file=sys.stderr)
        if args.mode == "open":
            print("Existing tabs were left in place. Check the session for any partial layout.", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print(f"{result['mode'].capitalize()} · {result['workspace']} · local session {args.session}")
    print(f"Base {result['base']} · {result['base_sha']}")
    for i, tab in enumerate(result["tabs"], 1):
        status = f" · {tab['status']} · {tab['branch']}" if "status" in tab else ""
        print(f"{i}. {tab['label']}{status}\n   {tab['purpose']}\n   cd -- {shlex.quote(tab['cwd'])}")
    if args.mode == "preview":
        print("No tabs opened. The locations above also work in ordinary terminal tabs.")
        if not result["ready"]:
            print("Opening is unavailable until every worktree is ready.")
        print("Tab approval", result["approval"])
    else:
        print(f"Verified {len(result['tabs'])} tabs in {result['workspace_id']}. No commands sent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
