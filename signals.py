"""Read selected GitHub.com item signals. Only a complete snapshot is returned."""

from datetime import UTC, datetime
import json
import os
import re
import subprocess

_LINK = re.compile(
    r"https://github\.com/([a-zA-Z0-9_][a-zA-Z0-9_-]*)/([a-zA-Z0-9_.-]+)/"
    r"(pull|issues)/([1-9][0-9]{0,9})"
)
_BATCH = 20
_PR = """
  url state updatedAt isDraft reviewDecision headRefOid
  commits(last: 1) { nodes { commit { oid statusCheckRollup { state } } } }
"""
_ISSUE = "url state stateReason updatedAt"
_REASONS = {"COMPLETED", "DUPLICATE", "NOT_PLANNED", "REOPENED", None}
_CHECKS = {"SUCCESS", "FAILURE", "ERROR", "PENDING", "EXPECTED"}
_REVIEWS = {"APPROVED", "CHANGES_REQUESTED", "REVIEW_REQUIRED"}


def _parse(url):
    match = _LINK.fullmatch(url) if isinstance(url, str) else None
    if not match or match[2] in (".", "..") or int(match[4]) > 2**31 - 1:
        raise ValueError("Expected https://github.com/owner/repo/pull/N or /issues/N.")
    return match[1], match[2], match[3], int(match[4])


def validate_url(url: str) -> bool:
    """Validate a canonical item URL offline. Raise ValueError on failure."""
    _parse(url)
    return True


def _request(batch):
    """Build one bounded, query-only operation with all caller input in GraphQL variables."""
    declarations, selections, variables = [], [], {}
    for i, (owner, repo, kind, number) in enumerate(batch):
        declarations.append(f"$o{i}:String!, $r{i}:String!, $n{i}:Int!")
        variables.update({f"o{i}": owner, f"r{i}": repo, f"n{i}": number})
        field, fields = ("pullRequest", _PR) if kind == "pull" else ("issue", _ISSUE)
        selections.append(
            f"q{i}: repository(owner:$o{i}, name:$r{i}) {{ "
            f"item: {field}(number:$n{i}) {{ {fields} }} }}"
        )
    query = "query Signals(" + ", ".join(declarations) + ") { " + " ".join(selections) + " }"
    try:
        response = subprocess.run(
            ["gh", "api", "graphql", "--hostname", "github.com", "--input", "-"],
            input=json.dumps({"query": query, "variables": variables}),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=60,
            encoding="utf-8",
            env={**os.environ, "GH_PROMPT_DISABLED": "1"},
        )
    except FileNotFoundError:
        raise RuntimeError("Install GitHub CLI (gh) before syncing evidence.") from None
    except (subprocess.TimeoutExpired, OSError, UnicodeError):
        raise RuntimeError("Could not read GitHub evidence. Check gh and network access.") from None
    if response.returncode:
        raise RuntimeError("GitHub query failed. Check gh auth status, access and rate limits.")
    try:
        payload = json.loads(response.stdout)
    except (ValueError, TypeError):
        raise RuntimeError("GitHub did not return valid JSON.") from None
    if not isinstance(payload, dict) or payload.get("errors") or not isinstance(payload.get("data"), dict):
        raise RuntimeError("GitHub returned incomplete evidence. Check access to all items and checks.")
    return payload["data"]


def _read(url, kind, item):
    if item["url"].lower() != url.lower():
        raise ValueError
    date = datetime.fromisoformat(item["updatedAt"])
    if date.utcoffset() is None:
        raise ValueError
    state = item["state"]
    updated = date.astimezone(UTC).date().isoformat()
    if kind == "issues":
        reason = item["stateReason"]
        if state not in {"OPEN", "CLOSED"} or reason not in _REASONS:
            raise ValueError
        return dict(state=state, state_reason=reason, updated=updated, checks="N/A", review="N/A")

    if state not in {"OPEN", "CLOSED", "MERGED"} or type(item["isDraft"]) is not bool:
        raise ValueError
    if state == "OPEN" and item["isDraft"]:
        state = "DRAFT"
    # Never attach the wrong commit's check results to a PR after its head changes.
    node, = item["commits"]["nodes"]
    commit = node["commit"]
    head = item["headRefOid"]
    if not re.fullmatch(r"[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?", head) or commit["oid"] != head:
        raise ValueError
    rollup = commit["statusCheckRollup"]
    if rollup is not None and rollup["state"] not in _CHECKS:
        raise ValueError
    review = item["reviewDecision"]
    if review is not None and review not in _REVIEWS:
        raise ValueError
    return dict(state=state, state_reason=None, updated=updated,
                checks=rollup["state"] if rollup is not None else "UNAVAILABLE",
                review=review if review is not None else "UNAVAILABLE")


def collect(urls: list[str]) -> dict[str, dict[str, str | None]]:
    """Raise ValueError for invalid links or RuntimeError for failed or incomplete reads."""
    if not isinstance(urls, list):
        raise ValueError("Provide a list of GitHub item links.")
    # Validate the entire selection before making the first network request.
    selected = {}
    for url in urls:
        parsed = _parse(url)
        selected[url] = parsed

    links = list(selected)
    signals = {}
    for start in range(0, len(links), _BATCH):
        batch = links[start:start + _BATCH]
        response = _request([selected[url] for url in batch])
        for i, url in enumerate(batch):
            try:
                signals[url] = _read(url, selected[url][2], response[f"q{i}"]["item"])
            except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
                raise RuntimeError(
                    f"Incomplete or inconsistent GitHub evidence at unique link {start + i + 1}. "
                    "Verify its canonical URL and permissions before refreshing."
                ) from None
    return signals
