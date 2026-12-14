"""Build one private, self-contained HTML snapshot of a GitHub review queue."""

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from html import escape
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PULLS = """
query Queue($owner: String!, $name: String!, $cursor: String, $titles: Boolean!) {
  repository(owner: $owner, name: $name) {
    items: pullRequests(first: 50, after: $cursor, states: [OPEN],
                        orderBy: {field: CREATED_AT, direction: ASC}) {
      nodes {
        number title @include(if: $titles) createdAt isDraft reviewDecision
        timelineItems(last: 1, itemTypes: [READY_FOR_REVIEW_EVENT, REVIEW_REQUESTED_EVENT]) {
          nodes {
            ... on ReadyForReviewEvent { createdAt }
            ... on ReviewRequestedEvent { createdAt }
          }
        }
        reviews(last: 1, states: [APPROVED, CHANGES_REQUESTED]) {
          nodes { submittedAt state }
        }
      }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""

ISSUES = """
query Blockers($owner: String!, $name: String!, $cursor: String, $titles: Boolean!, $label: String!) {
  repository(owner: $owner, name: $name) {
    items: issues(first: 100, after: $cursor, states: [OPEN], labels: [$label],
                  orderBy: {field: CREATED_AT, direction: ASC}) {
      nodes { number title @include(if: $titles) updatedAt }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""


def github(query, **variables):
    """No shell interpolation or command-line secrets, and never echo private API errors."""
    result = subprocess.run(
        ["gh", "api", "graphql", "--hostname", "github.com", "--input", "-"],
        input=json.dumps({"query": query, "variables": variables}),
        text=True, capture_output=True, timeout=60,
        env={**os.environ, "GH_PROMPT_DISABLED": "1"},
    )
    if result.returncode:
        raise RuntimeError("GitHub query failed. Check gh auth status, repository access and rate limit.")
    response = json.loads(result.stdout)
    if response.get("errors") or not (response.get("data") or {}).get("repository"):
        raise RuntimeError("GitHub returned an incomplete response. Check repository read permissions.")
    return response["data"]["repository"]["items"]


def pages(repo, titles, label=None):
    owner, name = repo.split("/")
    args = dict(owner=owner, name=name, titles=titles, cursor=None)
    if label is not None:
        args["label"] = label
    seen = set()
    while True:
        page = github(PULLS if label is None else ISSUES, **args)
        yield from page["nodes"]
        info = page["pageInfo"]
        if not info["hasNextPage"]:
            return
        cursor = info["endCursor"]
        if not cursor or cursor in seen:
            raise RuntimeError("GitHub returned an invalid pagination cursor.")
        seen.add(cursor)
        args["cursor"] = cursor


def timestamp(value):
    date = datetime.fromisoformat(value)
    if date.utcoffset() is None:
        raise ValueError("Missing time zone in GitHub data.")
    return date.astimezone(UTC)


def review_state(pull):
    """Return the active queue and its clock origin. Never treat a comment as approval."""
    if pull["isDraft"]:
        return "draft", timestamp(pull["createdAt"])
    events = pull["timelineItems"]["nodes"]
    start = timestamp(events[-1]["createdAt"] if events else pull["createdAt"])
    reviews = pull["reviews"]["nodes"]
    if reviews:
        last = reviews[-1]
        submitted = timestamp(last["submittedAt"])
        if submitted >= start:
            # With no required reviews GitHub can return a null aggregate decision.
            decision = pull["reviewDecision"] or last["state"]
            if decision == "CHANGES_REQUESTED":
                return "changes", submitted
            if decision == "APPROVED":
                return "approved", submitted
    return "review", start


@dataclass(frozen=True)
class Item:
    team: str
    repo: str
    number: int
    title: str
    status: str
    since: datetime

    def seconds(self, now):
        return max(0, int((now - self.since).total_seconds()))


def collect(repos, titles, labels):
    items = {}
    for repo, team in repos.items():
        for pull in pages(repo, titles):
            number = int(pull["number"])
            items[repo, number] = Item(team, repo, number, pull.get("title", "") if titles else "",
                                           *review_state(pull))
        for label in labels:
            for issue in pages(repo, titles, label):
                # An issue may carry multiple blocker labels. GitHub numbers are shared with PRs.
                number = int(issue["number"])
                items[repo, number] = Item(team, repo, number, issue.get("title", "") if titles else "",
                                           "blocked", timestamp(issue["updatedAt"]))
    return list(items.values())


def sample(now, titles):
    repos = {"example/checkout": "Team A", "example/catalog": "Team A",
             "example/ledger": "Team B", "example/sync": "Team B"}
    rows = [
        ("checkout", 91, "Keep basket state when payment is retried", "review", 527),
        ("checkout", 92, "Add order confirmation fixtures", "review", 85),
        ("catalog", 183, "Agree on a fallback for missing prices", "blocked", 1980),
        ("catalog", 184, "Restore missing item descriptions", "changes", 110),
        ("catalog", 185, "Document catalog refresh limits", "approved", 15),
        ("catalog", 186, "Test a partial inventory refresh", "draft", 55),
        ("ledger", 77, "Round tax at the invoice boundary", "review", 366),
        ("ledger", 78, "Confirm rounding policy for refunds", "blocked", 468),
        ("ledger", 79, "Add an export reconciliation check", "review", 112),
        ("ledger", 80, "Record import status on the summary page", "approved", 18),
        ("sync", 238, "Preserve cursor across retry attempts", "review", 255),
        ("sync", 239, "Surface upstream timeout in run history", "review", 35),
        ("sync", 240, "Compare backfill strategies", "draft", 24),
    ]
    return repos, [
        Item(repos["example/" + name], "example/" + name, number, title if titles else "",
             state, now - timedelta(minutes=minutes))
        for name, number, title, state, minutes in rows
    ]


def duration(seconds):
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m" if minutes else "<1m"
    if minutes < 1440:
        return f"{minutes // 60}h {minutes % 60:02d}m"
    return f"{minutes // 1440}d {minutes % 1440 // 60}h"


def parse_repos(values):
    repos = {}
    for value in values:
        team, _, repo = value.partition("=")
        team, repo = team.strip(), repo.strip()
        if (not team or not re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+", repo)
                or repo.split("/")[-1] in {".", ".."}):
            raise ValueError("Use --repo 'Team name=owner/repo'.")
        if repo.casefold() in {key.casefold() for key in repos}:
            raise ValueError("Assign each repository to exactly one team.")
        repos[repo] = team
    return repos


def check_refresh(path, marker):
    """Prevent an accidental cross-report or live-to-demo refresh in a trusted local folder."""
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("Use a regular local report path")
    if path.exists():
        with path.open("rb") as previous:
            if marker.encode("utf8") not in previous.read(4096):
                raise ValueError("Keep different reports, audiences and modes separate. Choose a fresh path for an older file.")


def save(path, document):
    """Replace only after a complete snapshot is on disk. Private mode on POSIX."""
    temp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with temp:
            temp.write(document.encode("utf-8"))
        os.replace(temp.name, path)
    except BaseException:
        Path(temp.name).unlink(missing_ok=True)
        raise


STYLE = """
:root { color-scheme: light; --ink: #14333e; --muted: #516771; --line: #d9e3e5;
  --paper: #fff; --jade: #137260; --alert: #a04415; --red: #9c3541; }
* { box-sizing: border-box }
[hidden] { display: none !important }
body { margin: 0; font: 15px/1.5 system-ui, sans-serif; color: var(--ink); background: #f4f7f7 }
.wrap { width: min(1180px, 93%); margin: auto }
header { color: white; background: #11313c }
header .wrap, .brand, .heading, .tools, .between { display: flex; align-items: center; gap: 12px }
header .wrap, .heading, .tools, .between { justify-content: space-between }
header .wrap { min-height: 61px; padding: 10px 0 }
.brand { font-weight: 650; letter-spacing: -.3px }
.brand svg { flex: none; color: #73e1be }
.tag { border: 1px solid #45717a; padding: 4px 10px; border-radius: 5px; color: #c4f5df;
  font-size: 11px; text-transform: uppercase; letter-spacing: 1.3px; font-weight: 700 }
.heading { margin: 28px 0 23px; flex-wrap: wrap }
h1, h2, h3, p { margin: 0 }
h1 { letter-spacing: -1.5px; font-size: clamp(30px, 5vw, 40px); line-height: 1.25 }
h2 { font-size: 18px; letter-spacing: -.45px }
h3 { font-size: 15px; overflow-wrap: anywhere }
p, small, summary, time { color: var(--muted) }
small, time { font-size: 12px }
time, .age, strong { font-variant-numeric: tabular-nums }
time { font-weight: 550 }
.metrics, .work { display: grid; gap: 16px; margin-bottom: 20px }
.metrics { grid-template-columns: repeat(4, 1fr) }
.work { grid-template-columns: minmax(0, 1fr) minmax(278px, 28%); align-items: start }
.panel { background: var(--paper); border: 1px solid var(--line); border-radius: 12px }
.metric { padding: 17px 20px }
.metric strong { display: block; font-size: 35px; letter-spacing: -1px; line-height: 1.35 }
.metric h2 { font-size: 14px; letter-spacing: 0 }
.metric p { font-size: 13px }
.late { --accent: var(--alert); --tint: #fff0df }
.blocked { --accent: var(--red); --tint: #fde8ed }
.changes { --accent: #564491; --tint: #f0edff }
.review, .approved { --accent: var(--jade); --tint: #def5ed }
.draft { --accent: var(--muted); --tint: #eaf0f2 }
strong { color: var(--accent) }
.dot { display: inline-block; width: 9px; height: 9px; background: var(--accent);
  border-radius: 50%; margin-right: 8px }
.tools { padding: 18px 20px; flex-wrap: wrap }
.filters { display: flex; gap: 7px; flex-wrap: wrap; max-width: 100% }
select { max-width: 100%; color: var(--ink); font: inherit; font-size: 13px; font-weight: 550;
  padding: 7px; border-radius: 6px; border: 1px solid #b8cbce; background: white }
table { border-collapse: collapse; width: 100%; text-align: left }
th, td { border-top: 1px solid #e5eced; padding: 13px 20px }
th { font-size: 12px; font-weight: 600; color: var(--muted); background: #f7fafa }
th:last-child, .age { text-align: right; white-space: nowrap }
td { font-size: 14px; font-weight: 600 }
td:first-child { overflow-wrap: anywhere }
td small { display: block; font-weight: 400 }
a { color: var(--ink); text-underline-offset: 3px; text-decoration-color: #85b5b2 }
a:hover { color: var(--jade); text-decoration-color: currentColor }
.badge { display: inline-block; font-size: 12px; font-weight: 650; color: var(--accent);
  background: var(--tint); border-radius: 5px; padding: 4px 8px; white-space: nowrap }
.age { font-size: 13px }
#empty { padding: 27px 20px; text-align: center }
aside { display: grid; gap: 16px }
aside > section { padding: 19px 20px }
.team { margin-top: 17px }
.team .between { align-items: baseline; gap: 7px; flex-wrap: wrap }
.team p, aside li, details, footer { font-size: 13px }
.bar { display: flex; margin: 7px 0; background: #e9eef1; border-radius: 4px;
  height: 9px; overflow: hidden; gap: 2px }
.bar span { background: var(--accent) }
aside ol { padding-left: 18px; margin: 0 }
aside li { margin-top: 11px; padding-left: 3px; color: var(--muted) }
li::marker { color: var(--jade); font-weight: 700 }
li b { color: var(--ink) }
details { margin: 13px 0 23px; overflow-wrap: anywhere }
summary { cursor: pointer; color: var(--jade); font-weight: 600 }
details p { margin-top: 7px }
footer { padding: 14px 0 30px; border-top: 1px solid var(--line); color: var(--muted) }
@media (max-width: 1020px) {
  .work { grid-template-columns: minmax(0, 1fr) }
  aside { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px }
}
@media (max-width: 740px) {
  .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px }
  .heading { margin: 20px 0 16px; gap: 6px }
  .heading p { font-size: 13px }
  .metric { padding: 13px }
  .metric strong { font-size: 29px }
  .metric p { font-size: 12px }
  aside { grid-template-columns: minmax(0, 1fr) }
  .tools { padding: 15px }
  thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%) }
  table, tbody { display: block }
  tr { display: grid; grid-template-columns: 1fr auto; padding: 12px 15px; gap: 10px;
    align-items: center; border-top: 1px solid var(--line) }
  td { border: 0; padding: 0 }
  td:first-child { grid-column: 1 / -1; min-width: 0 }
  td.age small { display: inline; margin-left: 4px }
  .brand { font-size: 13px; gap: 6px }
  .tag { font-size: 10px; letter-spacing: .5px; padding: 3px 6px }
}
@media print {
  .wrap { width: 100% }
  .filters { display: none }
  header, .tag { color: var(--ink); background: white }
  .work { display: block }
  .metrics { grid-template-columns: repeat(4, 1fr) }
  .panel, tr, aside section { break-inside: avoid }
  .work > section { break-inside: auto }
  aside { margin-top: 12px }
}
"""

SCRIPT = """
const rows = Array.from(document.querySelectorAll('tbody tr'));
const team = document.querySelector('#team');
const state = document.querySelector('#state');
function update() {
  let n = 0;
  for (const row of rows) {
    const matches = state.value === 'all' || row.dataset.state === state.value ||
      (state.value === 'act' && ['late', 'blocked', 'changes'].includes(row.dataset.state));
    row.hidden = !matches || (team.value !== 'all' && row.dataset.team !== team.value);
    if (!row.hidden) n++;
  }
  document.querySelector('#count').textContent = n + ' of ' + rows.length + ' items';
  document.querySelector('#empty').hidden = n !== 0;
}
team.addEventListener('change', update);
state.addEventListener('change', update);
document.querySelector('.filters').hidden = false;
update();
"""


STATES = {
    "late": "Overdue",
    "blocked": "Blocked",
    "changes": "Needs changes",
    "review": "Within target",
    "draft": "Draft",
    "approved": "Approved",
}
CLOCKS = {
    "late": "waiting", "review": "waiting", "blocked": "since update",
    "changes": "since review", "draft": "open", "approved": "since review",
}


def row_html(item, team_id, state, now, demo, scheduled=None):
    path = "issues" if state == "blocked" else "pull"
    title = escape(item.title) if item.title else ("Issue" if state == "blocked" else "Pull request")
    if not demo:
        url = f"https://github.com/{escape(item.repo)}/{path}/{item.number}"
        label = f"{title} ({escape(item.repo)} #{item.number})"
        title = f'<a href="{url}" rel="noreferrer" aria-label="{label}">{title}</a>'
    age, caption = duration(item.seconds(now)), CLOCKS[state]
    if scheduled is not None:
        caption = "Scheduled · " + age + " elapsed"
        age = (f"{scheduled // 3600}h {scheduled % 3600 // 60:02d}m" if scheduled >= 3600 else
               duration(scheduled) if scheduled else "0m")
    return f"""<tr data-team="{team_id}" data-state="{state}">
      <td>{title}<small>{escape(item.team)} · {escape(item.repo)} #{item.number}</small></td>
      <td><span class="badge {state}">{STATES[state]}</span></td>
      <td class="age" title="{item.since.isoformat()}">{escape(age)}
        <small>{escape(caption)}</small></td>
    </tr>"""


def team_html(team, counts):
    late = counts["late"]
    waiting = late + counts["review"]
    bars = "".join(f'<span class="{key}" style="flex:{counts[key]}"></span>'
                   for key in ("late", "review") if counts[key])
    return f"""<section class="team">
      <div class="between"><h3>{escape(team)}</h3><small>{waiting} waiting</small></div>
      <div class="bar" aria-hidden="true">{bars}</div>
      <p>{late} overdue · {counts["blocked"]} blocked · {counts["draft"]} draft{'s' if counts["draft"] != 1 else ''}</p>
    </section>"""


def classify(item, now, hours, calendar=None):
    """Return the queue state and scheduled wait in seconds when applicable."""
    if item.status != "review":
        return item.status, None
    scheduled = calendar[item.team].seconds(item.since, now) if calendar is not None else None
    wait = item.seconds(now) if scheduled is None else scheduled
    return ("late" if wait >= hours * 3600 else "review"), scheduled


def queue_marker(repos, labels, demo, hide_titles):
    """A path can be refreshed for the same audience or narrowed to omit titles."""
    scope = [demo, sorted((repo.casefold(), team) for repo, team in repos.items()), sorted(set(labels))]
    key = hashlib.sha256(json.dumps(scope).encode("ascii")).hexdigest()
    titles = "hidden" if hide_titles else "shown"
    return f'<meta name="review-scope" content="{key}" data-titles="{titles}">'


def check_queue(path, marker, hide_titles):
    # Removing titles is allowed. Restoring them needs a new destination.
    required = marker.partition(" data-titles=")[0] if hide_titles else marker
    check_refresh(path, required)


def render(repos, items, now, hours, labels, demo=False, calendar=None, *, hide_titles=False):
    if hide_titles and any(item.title for item in items):
        raise ValueError("Title-free queue requested but titles were returned")
    teams = {team: idx for idx, team in enumerate(dict.fromkeys(repos.values()))}
    if calendar is not None:
        if not teams.keys() <= calendar.keys():
            raise ValueError("Include all selected teams in the review calendar")
        for team in teams:
            calendar[team].accrued(now)
    by_team = {team: Counter() for team in teams}
    counts = Counter()
    work = []
    for item in items:
        state, scheduled = classify(item, now, hours, calendar)
        counts[state] += 1
        by_team[item.team][state] += 1
        work.append((state, item, scheduled))
    priority = {name: index for index, name in enumerate(STATES)}
    work.sort(key=lambda row: (priority[row[0]], -(row[2] or 0), row[1].since))
    rows = "".join(row_html(item, teams[item.team], state, now, demo, scheduled)
                   for state, item, scheduled in work)
    groups = "".join(team_html(t, by_team[t]) for t in teams)
    team_options = "".join(f'<option value="{i}">{escape(t)}</option>' for i, t in enumerate(teams))
    state_options = "".join(f'<option value="{s}">{t}</option>' for s, t in STATES.items())
    clock = "Scheduled wait" if calendar is not None else "Waiting"
    clock_note = ("Only configured team shifts count toward the review target. "
                  "Each waiting review also shows elapsed time, including nights, breaks and holidays. "
                  "Check actual coverage with the team." if calendar is not None
                  else "It includes nights and weekends.")
    metrics = [
        ("late", "Overdue reviews", f"{clock} {hours}h or more"),
        ("blocked", "Blocked issues", "Decide the next step"),
        ("changes", "Needs changes", "Back with the author"),
        ("review", "Within target", f"{clock} under {hours}h"),
    ]
    cards = "".join(f"""<div class="panel metric {state}">
      <h2><span class="dot"></span>{heading}</h2>
      <strong>{counts[state]}</strong><p>{explanation}</p></div>"""
                    for state, heading, explanation in metrics)
    digest = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()
    mode = "Synthetic demo" if demo else "GitHub snapshot"
    age_label = "Wait / age" if calendar is not None else "Elapsed"
    style = STYLE
    if calendar is not None:
        style += """
@media (max-width: 740px) {
  td.age { white-space: normal }
  td.age small { display: block; margin: 0; max-width: 11em }
}
"""
    origin = "starts" if calendar is not None else "counts all hours"
    pulls = len(items) - counts["blocked"]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
{queue_marker(repos, labels, demo, hide_titles)}
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none';
 form-action 'none'; style-src 'unsafe-inline'; script-src 'sha256-{digest}'">
<title>Review queue · {mode}</title>
<style>{style}</style>
</head>
<body>
<header><div class="wrap">
  <div class="brand">
    <svg width="30" height="28" viewBox="0 0 30 28" aria-hidden="true">
      <path d="M3 4h8l8 10h8M3 24h8l8-10M4 14h5" fill="none" stroke="currentColor"
        stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
    Engineering factory
  </div>
  <div class="tag">{mode}</div>
</div></header>
<main class="wrap">
  <div class="heading">
    <div>
      <h1>Review queue</h1>
      <p>{len(teams)} team{'s' if len(teams) != 1 else ''} · {len(repos)} {'repositories' if len(repos) != 1 else 'repository'} · {pulls} open PR{'s' if pulls != 1 else ''}</p>
    </div>
    <time datetime="{now.isoformat()}">Captured {now:%d %b %Y · %H:%M} UTC</time>
  </div>
  <div class="metrics">{cards}</div>
  <div class="work">
    <section class="panel">
      <div class="tools">
        <div><h2>Worklist</h2><small id="count" aria-live="polite">{len(items)} items</small></div>
        <div class="filters" hidden>
          <select id="team" aria-label="Filter worklist by team">
            <option value="all">All teams</option>{team_options}
          </select>
          <select id="state" aria-label="Filter worklist by state">
            <option value="act">Needs action</option><option value="all">All items</option>{state_options}
          </select>
        </div>
      </div>
      <table aria-label="Open pull requests and blocked issues">
        <thead><tr><th scope="col">Item</th><th scope="col">Status</th><th scope="col">{age_label}</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
      <p id="empty"{' hidden' if items else ''}>No items in this view.</p>
    </section>
    <aside>
      <section class="panel">
        <h2>Review load</h2><small>All teams · overdue and within target</small>
        {groups}
      </section>
      <section class="panel">
        <h2>At handoff</h2>
        <ol>
          <li><b>Duty reviewer</b> picks up the oldest overdue PR during the next staffed window.</li>
          <li><b>Team lead</b> names the decision owner, dependency and next check for each blocker.</li>
          <li><b>Author</b> resolves feedback and requests another review when ready.</li>
        </ol>
      </section>
    </aside>
  </div>
  <details>
    <summary>How to read the snapshot</summary>
    <p>Filters apply only to the worklist. Needs action shows overdue reviews, blockers and changes requested.
    The bars split each team's waiting reviews between overdue and within target.</p>
    <p>Review age {origin} from the latest review request or ready event, falling back to PR creation.
    An approval or request for changes can end the wait. A comment alone keeps it open.
    Use the {hours}h threshold for triage. {clock_note}</p>
    <p>Blocked issues have one of these labels — {escape(', '.join(labels))}.
    Their clock shows time since any update. The start of the blockage may be earlier or later.</p>
  </details>
  <footer>{'Synthetic examples only. Links are disabled.' if demo else 'Private snapshot. Recheck GitHub before acting.'}
    Team totals describe work in progress. Keep individual evaluation separate.</footer>
</main>
<script>{SCRIPT}</script>
</body></html>
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Use synthetic offline data")
    source.add_argument("--repo", metavar="TEAM=OWNER/REPO", action="append", help="Repeat for each repo")
    parser.add_argument("--output", type=Path, required=True, help="New .html file or a queue for the same audience")
    parser.add_argument("--review-hours", type=int, default=4, help="Hours until overdue (default 4)")
    parser.add_argument("--calendar", type=Path, help="Optional team shifts for review waits only")
    parser.add_argument("--blocked-label", action="append", help="Override blocker labels, repeat as needed")
    parser.add_argument("--hide-titles", action="store_true", help="Omit titles from query and snapshot")
    args = parser.parse_args(argv)
    if args.output.suffix.lower() not in {".html", ".htm"}:
        parser.error("Choose an HTML file as the output path.")
    if args.output.resolve() == Path(__file__).resolve().parent / "templates" / "pipeline.html":
        parser.error("Refusing to replace the pipeline template.")
    if args.calendar and args.calendar.resolve() == args.output.resolve():
        parser.error("Keep the review calendar separate from the output.")
    if args.review_hours < 1:
        parser.error("--review-hours must be a positive integer.")
    labels = args.blocked_label or ["blocked", "status:blocked"]
    if any(not label.strip() for label in labels):
        parser.error("Blocker labels must be non-empty.")
    try:
        calendar = None
        if args.calendar:
            from tools import review_calendar
            calendar = review_calendar.load(args.calendar, args.demo)
        if args.demo:
            now = datetime(2026, 4, 24, 13, tzinfo=UTC)
            repos, items = sample(now, not args.hide_titles)
        else:
            repos = parse_repos(args.repo)
        marker = queue_marker(repos, labels, args.demo, args.hide_titles)
        check_queue(args.output, marker, args.hide_titles)
        if not args.demo:
            items = collect(repos, not args.hide_titles, labels)
            now = datetime.now(UTC)
        document = render(repos, items, now, args.review_hours, labels, args.demo, calendar,
                          hide_titles=args.hide_titles)
        check_queue(args.output, marker, args.hide_titles)
        args.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        save(args.output, document)
    except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError, TypeError, KeyError, AttributeError) as error:
        print(f"Snapshot failed. {error}", file=sys.stderr)
        return 1
    print(f"Saved {args.output} ({len(items)} items from {len(repos)} repos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
