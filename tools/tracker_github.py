"""Bounded, read-only GitHub.com evidence for push, PR and deployment tracking.

The Events API is a recent activity feed. Its timestamps can lag. Always reconcile
with the branch tip. Commit dates are a fallback, never proof of the push time.
"""

from datetime import UTC, datetime
import json
import os
import re
import subprocess
from urllib.parse import quote

from tools.release import unique_fields

_PAGE_SIZE = 100
_MAX_PAGES = 3
_MAX_ENVIRONMENTS = 12
_UNAVAILABLE = (KeyError, TypeError, ValueError, AttributeError, OverflowError, RuntimeError)


class _ReadDenied(RuntimeError):
    """GitHub explicitly denied the integration or token access to a resource."""


def _unavailable(error, label, permission):
    if isinstance(error, _ReadDenied):
        return f"GitHub denied access (403). Check {permission} read access for this repository."
    return f"{label} unavailable, mismatched or incomplete."


def _repo(value):
    if (not isinstance(value, str)
            or not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_-]*/[a-zA-Z0-9_.-]+", value)
            or value.split("/")[-1] in {".", ".."}):
        raise ValueError("Expected owner/repository on GitHub.com.")
    return value


def _branch(value):
    if (not isinstance(value, str) or not value or not value.isprintable()
            or value.startswith("-") or value.endswith(".") or ".." in value or "@{" in value
            or any(c in value for c in " ~^:?*[\\")
            or any(not p or p.startswith(".") or p.endswith(".lock") for p in value.split("/"))):
        raise ValueError("Expected a concrete Git branch name.")
    return value


def _sha(value):
    if (not isinstance(value, str) or not re.fullmatch("[a-fA-F0-9]{40}", value)
            or value == "0" * 40):
        raise ValueError("Expected a full 40-character commit SHA.")
    return value.lower()


def _id(value):
    if type(value) is not int or not 0 < value < 2**53:
        raise ValueError("Expected a positive integer representable in the report.")
    return value


def _time(value):
    date = datetime.fromisoformat(value)
    if date.utcoffset() is None:
        raise ValueError
    return date.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _subject(value):
    # A single display line only. Never emit control characters or commit bodies.
    first = value.splitlines()[0] if value else ""
    return "".join(c for c in first if c.isprintable()).strip()[:240]


def _api(endpoint, query=None):
    """GET fixed paths or send an internally constructed, read-only GraphQL query."""
    args = ["gh", "api", "--hostname", "github.com"]
    if query is None:
        args += ["--method", "GET", endpoint]
    else:
        args += ["graphql", "--input", "-"]
    try:
        response = subprocess.run(
            args, input=json.dumps(query) if query else None,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8",
            timeout=30, env={**os.environ, "GH_PROMPT_DISABLED": "1"},
        )
        data = json.loads(response.stdout, object_pairs_hook=unique_fields)
        if response.returncode:
            # A secondary rate limit can also be a 403. Never echo the response body.
            if (isinstance(data, dict) and data.get("status") in (403, "403")
                    and data.get("message") in ("Resource not accessible by integration",
                                                "Resource not accessible by personal access token")):
                raise _ReadDenied("GitHub denied read access.")
            raise RuntimeError
        if query is not None and data.get("errors"):
            raise RuntimeError
        return data
    except _ReadDenied:
        raise
    except (OSError, subprocess.SubprocessError, *_UNAVAILABLE):
        raise RuntimeError("GitHub read failed. Check gh auth status, permissions and limits.") from None


def _commit_data(sha, data, branch=""):
    return dict(sha=sha, branch=branch, time=_time(data["committer"]["date"]),
                subject=_subject(data["message"]))


def commit(repo, sha):
    """Read a single exact commit without fetching the full file diff."""
    repo, sha = _repo(repo), _sha(sha)
    try:
        row = _api(f"repos/{repo}/git/commits/{sha}")
        if _sha(row["sha"]) != sha:
            raise ValueError
        return _commit_data(sha, row)
    except _UNAVAILABLE:
        raise RuntimeError("Could not confirm the requested GitHub commit.") from None


def _subjects(repo, shas):
    """Public PushEvent payloads can omit messages. Batch optional headline lookups."""
    owner, name = repo.split("/")
    heads = {}
    for start in range(0, len(shas), 25):
        batch = shas[start:start + 25]
        variables = {"owner": owner, "name": name}
        fields, params = [], []
        for i, sha in enumerate(batch):
            params.append(f"$v{i}:GitObjectID!")
            fields.append(f"c{i}:object(oid:$v{i}) {{ ... on Commit {{ oid messageHeadline }} }}")
            variables[f"v{i}"] = sha
        query = ("query Headlines($owner:String!, $name:String!, " + ", ".join(params) +
                 ") { repository(owner:$owner, name:$name) { " + " ".join(fields) + " }}")
        try:
            rows = _api("graphql", {"query": query, "variables": variables})["data"]["repository"]
            for i, sha in enumerate(batch):
                entry = rows[f"c{i}"]
                if entry and _sha(entry["oid"]) == sha:
                    heads[sha] = _subject(entry["messageHeadline"])
        except _UNAVAILABLE:
            # The exact SHA already came from GitHub. A missing display label
            # must never hide an otherwise valid push or imply that a check passed.
            break
    return heads


def pushes(repo, branch, limit):
    """Newest branch head first. The activity feed covers at most 300 repo events."""
    repo, branch = _repo(repo), _branch(branch)
    if _id(limit) > 300:
        raise ValueError("GitHub Events supports at most 300 recent events.")
    events, seen = [], set()
    try:
        for page in range(1, 4):
            rows = _api(f"repos/{repo}/events?per_page=100&page={page}")
            if not isinstance(rows, list):
                raise ValueError
            for row in rows:
                if row["type"] != "PushEvent":
                    continue
                payload = row["payload"]
                if payload["ref"] != "refs/heads/" + branch or payload["head"] == "0" * 40:
                    continue
                if row["repo"]["name"].lower() != repo.lower():
                    raise ValueError
                event_id = str(row["id"])
                if not re.fullmatch("[0-9]+", event_id):
                    raise ValueError
                if event_id in seen:
                    continue
                seen.add(event_id)
                sha = _sha(payload["head"])
                events.append(dict(sha=sha, branch=branch, time=_time(row["created_at"]),
                                   event_id=event_id))
                if len(events) == limit:
                    break
            if len(events) == limit or len(rows) < 100:
                break
        # Reconcile after reading events so a delayed or missing event can't
        # leave the latest visible head untracked.
        tip = _api(f"repos/{repo}/branches/{quote(branch, safe='')}")
        if tip["name"] != branch:
            raise ValueError
        head = _sha(tip["commit"]["sha"])
        latest = _commit_data(head, tip["commit"]["commit"], branch)
        if not events or events[0]["sha"] != head:
            events.insert(0, {**latest, "event_id": None})
        events = events[:limit]
    except _UNAVAILABLE:
        raise RuntimeError("Could not confirm the GitHub push feed and exact branch tip.") from None
    others = list(dict.fromkeys(row["sha"] for row in events if row["sha"] != head))
    subjects = {head: latest["subject"], **_subjects(repo, others)}
    for row in events:
        row["subject"] = subjects.get(row["sha"]) or "Push " + row["sha"][:12]
    return events


def pr(repo, number):
    """Ignore GitHub's synthetic test merge for open or closed-unmerged PRs."""
    repo, number = _repo(repo), _id(number)
    try:
        row = _api(f"repos/{repo}/pulls/{number}")
        if (_id(row["number"]) != number or row["base"]["repo"]["full_name"].lower() != repo.lower()
                or type(row["merged"]) is not bool or row["state"] not in {"open", "closed"}):
            raise ValueError
        merged, closed = row["merged"], row["state"] == "closed"
        if merged and not closed:
            raise ValueError
        return dict(head=_sha(row["head"]["sha"]), branch=_branch(row["head"]["ref"]),
                    merged=merged, merge_sha=_sha(row["merge_commit_sha"]) if merged else None,
                    closed=closed, subject=_subject(row["title"]),
                    time=_time(row["merged_at"] if merged else row["updated_at"]),
                    base=_branch(row["base"]["ref"]))
    except _UNAVAILABLE:
        raise RuntimeError("Could not confirm the requested GitHub pull request.") from None


def _pages(endpoint, field=None, *, expected_sha=None):
    """Do not report complete evidence when the read budget truncates results."""
    rows, expected, page_ids = [], None, set()
    sep = "&" if "?" in endpoint else "?"
    for page in range(1, _MAX_PAGES + 1):
        data = _api(f"{endpoint}{sep}per_page={_PAGE_SIZE}&page={page}")
        if expected_sha is not None and _sha(data["sha"]) != expected_sha:
            raise ValueError
        if field:
            count = data["total_count"]
            if type(count) is not int or count < 0 or (expected is not None and count != expected):
                raise ValueError
            expected = count
            data = data[field]
        if not isinstance(data, list) or len(data) > _PAGE_SIZE:
            raise ValueError
        # A row repeated across pages can hide an item when a live collection
        # changes while being paged. Treat the snapshot as incomplete.
        ids = [_id(row.get("id", row.get("number"))) for row in data]
        keys = ([(ident, _id(row["run_attempt"])) for ident, row in zip(ids, data)]
                if field == "workflow_runs" else ids)
        # Identical repeat links to one PR are harmless. Conflicting links,
        # duplicate check results and overlap across pages are not.
        repeated = len(set(keys)) != len(data)
        if repeated and endpoint.endswith("/pulls"):
            unique = {}
            repeated = any(unique.setdefault(k, row) != row for k, row in zip(keys, data))
        if repeated or page_ids.intersection(ids):
            raise ValueError
        page_ids.update(ids)
        rows.extend(data)
        if len(data) < _PAGE_SIZE or len(rows) == expected:
            if expected is not None and len(rows) != expected:
                raise ValueError
            return rows
    raise RuntimeError("GitHub evidence exceeds the bounded read budget.")


def associated(repo, sha):
    """Return same-repo PRs whose current head is exactly this commit."""
    repo, sha = _repo(repo), _sha(sha)
    numbers = []
    try:
        for item in _pages(f"repos/{repo}/commits/{sha}/pulls"):
            head = item["head"]
            if (head["repo"] and head["repo"]["full_name"].lower() == repo.lower()
                    and item["base"]["repo"]["full_name"].lower() == repo.lower()
                    and _sha(head["sha"]) == sha):
                numbers.append(_id(item["number"]))
    except _UNAVAILABLE:
        raise RuntimeError("Could not confirm GitHub pull requests for this commit.") from None
    return list(dict.fromkeys(numbers))


_STATES = {
    "success": "success", "failure": "failure", "error": "failure",
    "startup_failure": "failure", "timed_out": "failure",
    "pending": "pending", "expected": "pending", "queued": "pending",
    "requested": "pending", "in_progress": "running", "running": "running",
    "waiting": "waiting", "action_required": "waiting",
    "cancelled": "cancelled", "skipped": "skipped", "neutral": "skipped",
    "inactive": "inactive",
}


def _run_state(row):
    status = row["status"]
    # A queued rerun must not inherit an earlier attempt's conclusion.
    if status == "completed":
        return _STATES.get(row["conclusion"], "unknown")
    if status in {"queued", "requested", "pending", "waiting", "in_progress"}:
        return _STATES[status]
    return "unknown"


def _name(value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError
    return value


def _workflows(repo, sha):
    rows = _pages(f"repos/{repo}/actions/runs?head_sha={sha}", "workflow_runs")
    latest, covered = {}, {}
    for row in rows:
        if _sha(row["head_sha"]) != sha or row["repository"]["full_name"].lower() != repo.lower():
            raise ValueError
        suite = _id(row["check_suite_id"]) if row.get("check_suite_id") is not None else None
        if suite is not None:
            covered[suite] = None  # Known schedule or superseded attempt until selected below.
        event = _name(row["event"])
        if event == "schedule":
            continue
        ident, workflow, attempt = _id(row["id"]), _id(row["workflow_id"]), _id(row["run_attempt"])
        branch = _branch(row["head_branch"]) if row["head_branch"] is not None else ""
        name = _name(row["name"] or f"Workflow {workflow}")
        key = f"workflow:{workflow}:{event}:{branch}"
        created, current = _time(row["created_at"]), _time(row["updated_at"])
        if datetime.fromisoformat(current) < datetime.fromisoformat(created):
            raise ValueError
        # Higher IDs supersede older executions even if an older run finished later.
        rank = (ident, attempt, current)
        if key not in latest or rank > latest[key][0]:
            latest[key] = rank, suite, dict(
                id=ident, key=key, attempt=attempt, name=name, branch=branch, event=event,
                state=_run_state(row), created=created, time=current,
                url=f"https://github.com/{repo}/actions/runs/{ident}",
            )
    for _, suite, item in latest.values():
        if suite is not None:
            covered[suite] = item
    return [item for _, _, item in latest.values()], covered


def _checks(repo, sha, covered):
    rows = _pages(f"repos/{repo}/commits/{sha}/check-runs?filter=latest", "check_runs")
    latest = {}
    for row in rows:
        if _sha(row["head_sha"]) != sha:
            raise ValueError
        ident, app, name = _id(row["id"]), row["app"], _name(row["name"])
        suite = row.get("check_suite")
        suite_id = _id(suite["id"]) if suite is not None else None
        state, branch = _run_state(row), ""
        if app["slug"] == "github-actions":
            if suite_id in covered:
                workflow = covered[suite_id]
                if workflow is None or state in {"success", "skipped", workflow["state"]}:
                    continue
                # Retain a failed check even when its workflow reports success.
                branch = workflow["branch"]
                key = f"job:{suite_id}:{name}"
            else:
                key = f"orphan:{suite_id or ident}:{name}"
        else:
            # The same app can run distinct suites with identical check names.
            key = f"check:{_id(app['id'])}:{suite_id or ident}:{name}"
        if key not in latest or ident > latest[key]["id"]:
            created = _time(row.get("started_at") or row.get("created_at") or row["completed_at"])
            current = _time(row["completed_at"]) if row.get("completed_at") else created
            if datetime.fromisoformat(current) < datetime.fromisoformat(created):
                raise ValueError
            latest[key] = dict(
                id=ident, key=key, attempt=1, name=name, branch=branch, state=state,
                url=f"https://github.com/{repo}/commit/{sha}/checks", created=created, time=current,
            )
    return list(latest.values())


def _statuses(repo, sha):
    """Legacy CI integrations use commit statuses separately from check runs."""
    rows = _pages(f"repos/{repo}/commits/{sha}/status", "statuses", expected_sha=sha)
    latest = {}
    for row in rows:
        ident, context = _id(row["id"]), _name(row["context"])
        if row.get("url") and row["url"].lower() != f"https://api.github.com/repos/{repo}/statuses/{sha}".lower():
            raise ValueError
        key = "status:" + context.casefold()
        if key not in latest or ident > latest[key]["id"]:
            created, current = _time(row["created_at"]), _time(row["updated_at"])
            if datetime.fromisoformat(current) < datetime.fromisoformat(created):
                raise ValueError
            state = row["state"]
            if state not in {"error", "failure", "success", "pending"}:
                raise ValueError
            latest[key] = dict(
                id=ident, key=key, attempt=1, name=context, branch="", state=_STATES[state],
                url=f"https://github.com/{repo}/commit/{sha}", created=created, time=current,
            )
    return list(latest.values())


def _deployment_status(repo, ident, name, created):
    path = f"repos/{repo}/deployments/{ident}"
    statuses = _api(path + "/statuses?per_page=100")
    if not isinstance(statuses, list) or len(statuses) >= 100:
        raise ValueError
    if not statuses:
        return "pending", created, ""
    if len({_id(status["id"]) for status in statuses}) != len(statuses):
        raise ValueError
    latest = max(statuses, key=lambda status: _id(status["id"]))
    if latest["deployment_url"].lower() != f"https://api.github.com/{path}".lower():
        raise ValueError
    if latest.get("environment") and latest["environment"].casefold() != name.casefold():
        raise ValueError
    current = _time(latest["created_at"])
    if datetime.fromisoformat(current) < datetime.fromisoformat(created):
        raise ValueError
    state = _STATES.get(latest["state"], "unknown")
    # Do not publish arbitrary log URLs, query strings or external environments.
    link = latest.get("log_url") or latest.get("target_url") or ""
    if not re.fullmatch(r"https://github\.com/" + re.escape(repo) +
                        r"/actions/runs/[0-9]+(?:/(?:job|attempts)/[0-9]+)?", link, re.I):
        link = ""
    return state, current, link


def _deployments(repo, sha, errors):
    newest = {}
    for row in _pages(f"repos/{repo}/deployments?sha={sha}"):
        if _sha(row["sha"]) != sha:
            raise ValueError
        name = _name(row["environment"])
        key, ident = name.casefold(), _id(row["id"])
        if key not in newest or ident > newest[key][0]:
            newest[key] = ident, name, _time(row["created_at"]), row
    # Select the deployment before reading its statuses. An inactivity notice on
    # an older deployment cannot override a newer one in the same environment.
    if len(newest) > _MAX_ENVIRONMENTS:
        raise RuntimeError("Deployment environment limit exceeded.")
    deployments = []
    for ident, name, created, row in newest.values():
        task = _name(row["task"])
        transient = row.get("transient_environment")
        production = row.get("production_environment")
        if any(value is not None and type(value) is not bool for value in (transient, production)):
            raise ValueError
        try:
            if task != "deploy" or transient is True:
                # A restart, teardown or preview must not inherit an older success.
                state, current, link = "skipped", created, ""
            elif transient is None:
                raise ValueError
            else:
                state, current, link = _deployment_status(repo, ident, name, created)
        except _UNAVAILABLE as error:
            state, current, link = "unknown", created, ""
            errors.append(_unavailable(error, f"Deployment status for ID {ident}", "Deployments"))
        deployments.append(dict(id=ident, name=name, state=state, created=created, time=current,
                                url=link, task=task, production=production, transient=transient))
    return deployments


def inspect_sha(repo, sha):
    """Inspect one commit. Any errors mean incomplete evidence, never a green result.

    At most three pages per source, plus one status page for each of up to twelve
    distinct environments. Workflow runs, checks and legacy CI statuses remain
    separate. Scheduled workflows are excluded from push evidence.
    """
    repo, sha = _repo(repo), _sha(sha)
    errors, runs, deployments, covered = [], [], [], {}
    try:
        runs, covered = _workflows(repo, sha)
    except _UNAVAILABLE as error:
        errors.append(_unavailable(error, "Actions runs", "Actions"))
    try:
        runs.extend(_checks(repo, sha, covered))
    except _UNAVAILABLE as error:
        errors.append(_unavailable(error, "Commit checks", "Checks"))
    try:
        deployments = _deployments(repo, sha, errors)
    except _UNAVAILABLE as error:
        errors.append(_unavailable(error, "Deployments", "Deployments"))
    try:
        runs.extend(_statuses(repo, sha))
    except _UNAVAILABLE as error:
        errors.append(_unavailable(error, "Commit statuses", "Commit statuses"))
    if any(row["state"] == "unknown" for row in runs + deployments) and not errors:
        errors.append("Unrecognized GitHub state.")
    return dict(runs=runs, deployments=deployments, errors=list(dict.fromkeys(errors)))
