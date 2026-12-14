"""Plan a release locally, reconcile it, or publish unlabelled GitHub issues."""

import argparse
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
from tools.file_scope import related_paths


class PlanError(ValueError):
    """Invalid input or unsafe publication."""


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise PlanError("duplicate JSON field")
        obj[key] = value
    return obj


def fields(obj, required, where):
    if not isinstance(obj, dict) or set(obj) != set(required.split()):
        raise PlanError(f"{where} needs exactly these fields: {required}")


def slug(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", value) or "--" in value:
        raise PlanError(f"{value!r} must be a short lowercase slug without double hyphens")
    return value


def line(value, field):
    if (not isinstance(value, str) or not value.strip() or not value.isprintable()
            or "<!--" in value or value.strip().startswith("#") or len(value) > 2000):
        raise PlanError(f"{field} must be one nonblank, printable line without headings or markers")


def validate(plan):
    fields(plan, "release teams items", "plan")
    slug(plan["release"])
    if not isinstance(plan["teams"], dict) or not plan["teams"]:
        raise PlanError("teams must map team names to concurrent work limits")
    for team, capacity in plan["teams"].items():
        slug(team)
        if type(capacity) is not int or capacity < 1:
            raise PlanError(f"{team} needs a positive integer capacity")
    if not isinstance(plan["items"], list) or not plan["items"]:
        raise PlanError("items must be a nonempty list")
    ids = set()
    for item in plan["items"]:
        fields(item, "id team title paths depends_on outcome acceptance rollback", "item")
        key = slug(item["id"])
        if key in ids:
            raise PlanError(f"duplicate item {key}")
        ids.add(key)
        if slug(item["team"]) not in plan["teams"]:
            raise PlanError(f"{key} has an unknown team")
        for name in ("title", "outcome", "rollback"):
            line(item[name], f"{key}.{name}")
        if len(item["title"]) > 160:
            raise PlanError(f"{key} title exceeds 160 characters")
        for name in ("acceptance", "depends_on", "paths"):
            values = item[name]
            if not isinstance(values, list) or (not values and name != "depends_on"):
                raise PlanError(f"{key}.{name} needs a list of entries")
            for value in values:
                line(value, f"{key}.{name}")
            if len(set(values)) != len(values):
                raise PlanError(f"duplicate entry in {key}.{name}")
        for path in item["paths"]:
            if any(part.lower() in (".", "..", ".git") or not re.fullmatch(r"[\w.+-]+", part)
                   for part in path.split("/")):
                raise PlanError(f"{key} needs exact repository-relative file paths")
        if len(set(map(str.casefold, item["paths"]))) != len(item["paths"]):
            raise PlanError(f"ambiguous case in {key}.paths")
    for item in plan["items"]:
        missing = set(item["depends_on"]) - ids
        if missing:
            raise PlanError(f"{item['id']} has unknown dependencies: {sorted(missing)}")


def schedule(plan):
    """Greedy, declaration-order tie-breaking. Never schedule blockers in the same wave."""
    validate(plan)
    pending = {item["id"]: item for item in plan["items"]}
    related = related_paths(path for item in pending.values() for path in item["paths"])
    result, previous = [], {}
    wave = 0
    while pending:
        wave += 1
        room = plan["teams"].copy()
        selected, owners = [], {}
        for key, item in pending.items():
            team = item["team"]
            paths = [path.casefold() for path in item["paths"]]
            if not room[team] or any(dep in pending for dep in item["depends_on"]):
                continue
            scope = [other for path in paths for other in related[path]]
            if any(path in owners for path in scope):
                continue
            deps = dict.fromkeys(item["depends_on"])
            deps.update({previous[path]: None for path in scope if path in previous})
            selected.append({**item, "wave": wave, "requires": list(deps)})
            owners.update({path: key for path in paths})
            room[team] -= 1
        if not selected:
            raise PlanError(f"dependency cycle blocks: {', '.join(pending)}")
        for item in selected:
            del pending[item["id"]]
        previous.update(owners)
        result.extend(selected)
    return result


def identity(release, key):
    return f"[{release}/{key}]", f"<!-- engineering-factory:{release}:{key} -->"


def issue(release, item, numbers, *, preview=False):
    prefix, marker = identity(release, item["id"])
    if len(item["requires"]) > 10:
        raise PlanError(f"{item['id']} needs over 10 dependencies. Split it into smaller issues.")
    refs = []
    for dep in item["requires"]:
        if dep in numbers:
            refs.append(f"#{numbers[dep]}")
        elif preview:
            refs.append(f"pending({dep})")
        else:
            raise PlanError(f"{item['id']} needs a published issue for {dep}")
    scope = ", ".join(f"`{path}`" for path in item["paths"])
    criteria = "\n".join(f"- {test}" for test in item["acceptance"])
    body = (
        f"## Outcome\n{item['outcome']}\n\nTeam `{item['team']}` · Planned files {scope}\n\n"
        f"## Acceptance\n{criteria}\n\n## Rollback\n{item['rollback']}\n\n"
        f"## Dependencies\n{', '.join(refs) or 'None'}\n\n{marker}"
    )
    # Match the factory's 12,000-character issue limit with room for real numbers.
    if len(body) + 20 * len(refs) >= 12000:
        raise PlanError(f"{item['id']} issue body is too long")
    return {"title": f"{prefix} {item['title']}", "body": body}


def api(endpoint, payload=None):
    args = ["gh", "api", "--hostname", "github.com", "--method",
            "GET" if payload is None else "POST", endpoint]
    if payload is not None:
        args.extend(["--input", "-"])
    response = subprocess.run(
        args, input=None if payload is None else json.dumps(payload),
        capture_output=True, encoding="utf-8", timeout=60,
        env={**os.environ, "GH_PROMPT_DISABLED": "1"},
    )
    if response.returncode:
        raise PlanError(f"GitHub request failed ({response.returncode}). Check gh auth status and permissions.")
    return json.loads(response.stdout, object_pairs_hook=unique_fields)


def existing_issues(repo, release, items, publish):
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", repo)
            or repo.split("/")[1] in (".", "..")):
        raise PlanError("use --repo OWNER/REPO on github.com")
    info = api(f"repos/{repo}")
    if info["full_name"].lower() != repo.lower() or info["private"] is not True:
        raise PlanError("expected the exact private repository you named")
    if publish and (info["archived"] or info["disabled"] or not info["has_issues"]):
        raise PlanError("target must be active with GitHub Issues enabled")
    identifiers = {item["id"]: identity(release, item["id"]) for item in items}
    found = {}
    page = 1
    while True:
        batch = api(f"repos/{repo}/issues?state=all&per_page=100&sort=created&direction=asc&page={page}")
        if not isinstance(batch, list):
            raise PlanError("GitHub returned an unexpected issue list")
        for row in batch:
            if "pull_request" in row:
                continue
            for key, (prefix, marker) in identifiers.items():
                if row["title"].startswith(prefix) or marker in (row["body"] or ""):
                    if key in found:
                        raise PlanError(f"duplicate issues found for {key}, reconcile manually")
                    found[key] = row
        if len(batch) < 100:
            return found
        page += 1


def number(row):
    if type(row["number"]) is not int or row["number"] <= 0:
        raise PlanError("invalid GitHub issue number")
    return row["number"]


def verify(row, expected):
    if row.get("state") == "closed" and row.get("state_reason") != "completed":
        raise PlanError(f"#{number(row)} closed without completion. Reconcile before publishing.")
    if (row["title"] != expected["title"]
            or (row["body"] or "").replace("\r\n", "\n").strip() != expected["body"]):
        raise PlanError(f"#{number(row)} differs from plan. Resolve the drift before publishing.")


def run(plan, repo=None, publish=False, limit=None):
    if publish and not repo:
        raise PlanError("--publish requires --repo OWNER/REPO")
    if limit is not None and limit < 1:
        raise PlanError("--limit must be positive")
    items = schedule(plan)[:limit]
    release = plan["release"]
    found = existing_issues(repo, release, items, publish) if repo is not None else {}
    numbers = {key: number(row) for key, row in found.items()}
    # Check every existing issue and pre-render all new ones before making any POST.
    for item in items:
        key = item["id"]
        expected = issue(release, item, numbers, preview=key not in found)
        if key in found:
            verify(found[key], expected)
    rows = []
    for item in items:
        key = item["id"]
        payload = issue(release, item, numbers, preview=not publish)
        action = "plan" if repo is None else "would create"
        if key in found:
            action = f"reuse {found[key]['state']}"
        elif publish:
            created = api(f"repos/{repo}/issues", payload)
            verify(created, payload)
            numbers[key] = number(created)
            action = "created"
        rows.append({
            "wave": item["wave"], "id": key, "team": item["team"], "paths": item["paths"],
            "requires": item["requires"], "action": action, "number": numbers.get(key), **payload,
        })
    mode = "publish" if publish else "reconcile" if repo else "offline"
    return {"release": release, "mode": mode, "repo": repo, "items": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--repo", help="reconcile against private OWNER/REPO on github.com")
    parser.add_argument("--publish", action="store_true", help="create missing issues without labels")
    parser.add_argument("--limit", type=int, help="select only the first N scheduled items, counting existing ones")
    parser.add_argument("--json", action="store_true", help="include complete issue bodies")
    args = parser.parse_args(argv)
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
        result = run(plan, args.repo, args.publish, args.limit)
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        print(f"Release stopped: {exc}", file=sys.stderr)
        if args.publish:
            print("Check for partial publication with --repo before retrying.", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"{result['release']} | {result['mode']} | {result['repo'] or 'no remote'}")
        for row in result["items"]:
            ref = f" #{row['number']}" if row["number"] else ""
            print(f"Wave {row['wave']} · {row['team']} · {row['action']}{ref} · {row['title']}")
            print(f"  after {', '.join(row['requires']) or 'nothing'} · {', '.join(row['paths'])}")
        print("No readiness labels applied. Only mark in-scope, approved items factory:ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
