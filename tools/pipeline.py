"""Read-only, per-commit pipeline tracking. No deploy, retry or approval operations."""
import argparse
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
import fcntl
import base64
import hashlib
import json
from pathlib import Path
import re
import sys
import threading
import time

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.dashboard import save
from tools.release import unique_fields

ROOT = Path(__file__).resolve().parents[1]
STATES = {"success", "failure", "pending", "running", "waiting", "cancelled",
          "skipped", "inactive", "unknown"}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def timestamp(value):
    check(isinstance(value, str), 'Invalid timestamp')
    try:
        parsed = datetime.fromisoformat(value)
        check(parsed.tzinfo is not None, "Use timezone-aware dates")
        return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds")
    except OverflowError:
        raise ValueError("Timestamp outside supported UTC dates") from None


def now():
    return timestamp(datetime.now(timezone.utc).isoformat())


def valid_sha(sha):
    return isinstance(sha, str) and re.fullmatch("[0-9a-f]{40}", sha) and int(sha, 16) != 0


def name(value):
    return isinstance(value, str) and 0 < len(value) <= 200 and value.strip() == value and value.isprintable()


def empty():
    return dict(runs=[], deployments=[], errors=[])


def read_feed(path, repo, at=None, offline=True):
    """Read a cumulative receipt file. Repeated pushes require explicit identities."""
    check(not path.is_symlink() and path.is_file() and path.stat().st_size <= 5_000_000,
          "Use a regular, unlinked receipt file under 5 MB")
    heads, rows, states, earliest = {}, {}, {}, {}
    cutoff = timestamp(at or now())
    for i, line in enumerate(path.read_text(encoding="utf8").splitlines(), 1):
        if not line.strip():
            continue
        e = json.loads(line, object_pairs_hook=unique_fields)
        error = f"Invalid receipt at line {i}"
        check(isinstance(e, dict) and e.get("repo") == repo and valid_sha(e.get("sha")), error)
        sha, when, kind = e["sha"], timestamp(e["time"]), e["kind"]
        check(when <= cutoff, f"Future receipt at line {i}")
        event = e.pop("push_id", None)
        check(event is None or (offline and isinstance(event, str) and
              re.fullmatch(r"[A-Za-z0-9._-]{1,80}", event)), error)
        if kind == "push":
            check(offline and set(e) == {"repo", "sha", "time", "kind", "branch", "subject"}
                  and name(e["branch"]) and name(e["subject"]), error)
            head = dict(sha=sha, time=when, branch=e["branch"], subject=e["subject"],
                        event_id=event, origin="receipt")
            key = sha, event
            check(heads.get(key, head) == head, "Repeated pushes need distinct push_id values")
            heads[key] = head
            continue
        check(kind in {"ci", "deploy"} and set(e) == {
            "repo", "sha", "time", "kind", "state", "name", "attempt"
        } and name(e["name"]) and e["state"] in STATES and type(e["attempt"]) is int
              and 0 < e["attempt"] < 2**53, error)
        if offline:
            # Check even superseded rows. A retry must not conceal bad lineage.
            pair = sha, event
            earliest[pair] = min(earliest.get(pair, when), when)
        key = sha, event, kind, e["name"].casefold()
        order = e["attempt"], when
        identity = key, order
        check(states.setdefault(identity, e["state"]) == e["state"],
              "Conflicting receipts for same attempt and time")
        if key not in rows or order > rows[key][0]:
            rows[key] = order, dict(id=e["attempt"], name=e["name"], state=e["state"],
                                    url="", time=when, origin="Receipt")
    if offline:
        check(heads and len(heads) <= 100, "Include between 1 and 100 pushes in the offline file")
        for sha, event in heads:
            if not event:
                check(sum(s == sha for s, _ in heads) == 1, "Repeated pushes need explicit push_id values")
        for key, when in earliest.items():
            check(key in heads, "Every receipt needs a matching push")
            check(when >= heads[key]["time"], "Receipt predates push")
    evidence = {}
    for (sha, event, kind, _), (_, row) in rows.items():
        key = sha, event
        evidence.setdefault(key, empty())["runs" if kind == "ci" else "deployments"].append(row)
    return list(heads.values()), evidence


def combine(live, extra):
    result = empty()
    for field in ("runs", "deployments"):
        result[field] = live[field] + extra[field]
    result["errors"] = live["errors"] + extra["errors"]
    return result


def summarize(item, target):
    data = item["evidence"]
    review = item.get("pr")
    if item.get("errors") or data["errors"]:
        return "Incomplete", "Check access or connection and refresh. Some evidence is unavailable."
    if review and review["head"] != item["sha"]:
        return "Superseded", "A newer PR head exists. Follow that revision separately."
    if review and review["closed"] and not review["merged"]:
        return "Closed", "This PR closed without merging. Verify any independent deployments."
    seen = data["runs"] + data["deployments"]
    env = [x for x in data["deployments"] if x["name"].casefold() == target.casefold()]
    if len(env) > 1:
        return "Incomplete", "Multiple sources report this target. Choose one authoritative deployment feed."
    if env and target.casefold() in {"production", "prod"} and env[0].get("production") is False:
        return "Incomplete", "The target name suggests production but GitHub marks it as non-production."
    if any(x["state"] == "failure" for x in seen):
        return "Failed", "Open the failing run or deployment and verify the affected revision."
    if any(x["state"] == "cancelled" for x in seen):
        return "Cancelled", "Confirm cancellation was expected before requesting a retry."
    if any(x["state"] == "waiting" for x in seen):
        return "Waiting", "Check the pending environment or pipeline gate with its owner."
    if any(x["state"] in ("pending", "running") for x in seen):
        return "Running", "Wait for the listed jobs and deployments to finish."
    if any(x["state"] == "unknown" for x in seen):
        return "Incomplete", "Resolve the missing status before relying on this result."
    if review and not review["merged"]:
        return "In review", "Check the PR and required reviews. No merge has been recorded."
    if env and env[0]["state"] == "inactive":
        return "Inactive", "The deployment is no longer active. Check its replacement or rollback."
    if env and env[0]["state"] == "success":
        return "Deployed", "Target deployment reported success. Verify the service journey and health."
    if not seen:
        return "No evidence", "No matching pipeline or deployment reported for this commit."
    return "Awaiting target", f"No successful deployment to {target} recorded for this revision."


def blank(repo, target, mode):
    return dict(version=1, repo=repo, target=target, mode=mode, updated=None, changes=[], errors=[])


def observe(previous, github, branches=(), prs=(), shas=(), limit=5, workers=3, feed=None, at=None):
    """One round of independent, read-only observers. Persist observed transitions."""
    repo, target = previous["repo"], previous["target"]
    result = blank(repo, target, previous["mode"])
    at = at or now()
    result["updated"] = at
    old = {i["key"]: i for i in previous["changes"]}
    sources = {}
    links = {}
    known = {}
    pinned, unavailable, missing_pr = set(), set(), set()
    heads, receipts = read_feed(feed, repo, at, not github) if feed else ([], {})

    def register(head, pr_number=None):
        sha, branch, event = head["sha"], head["branch"], head.get("event_id")
        check(valid_sha(sha), "Invalid push identity")
        token = str(pr_number) if pr_number else "branch:" + branch
        seed = token + "/" + str(event or "")
        key = sha + "-" + hashlib.sha256(seed.encode()).hexdigest()[:12]
        if not pr_number and github and branch:
            # A delayed event should adopt an already observed tip instead of
            # creating a duplicate. A later push of the same SHA gets its own key.
            matches = [prev for prev in old.values() if prev["sha"] == sha and prev["branch"] == branch
                       and not prev.get("explicit_pr") and prev["key"] not in sources]
            exact = next((x for x in matches if x.get("event_id") == event), None)
            fallback = next((x for x in matches if not x.get("event_id")), None)
            if exact:
                key = exact["key"]
            elif event and fallback:
                key = fallback["key"]
            elif not event and len(matches) == 1 and matches[0].get("is_tip"):
                # The event has aged out of the events feed but the tip has not moved.
                key = matches[0]["key"]
                head = dict(head, event_id=matches[0]["event_id"], time=matches[0]["time"], origin="event")
            elif key in old:
                key = sha + "-" + hashlib.sha256((seed + "/" + at).encode()).hexdigest()[:12]
        sources[key] = dict(head, key=key, explicit_pr=pr_number)
        if pr_number:
            links[key] = pr_number
        return key

    for head in heads:
        register(head)

    # A PR, branch and pinned commit can require the same read. Share that
    # exact read (or its failure) in this observation only. Never hold the
    # lock across I/O or submit a nested job to a possibly exhausted pool.
    reads, guard = {}, threading.Lock()

    def once(operation, *args):
        key = operation, args
        with guard:
            first = key not in reads
            if first:
                reads[key] = Future()
            pending = reads[key]
        if first:
            try:
                pending.set_result(getattr(github, operation)(repo, *args))
            except BaseException as exc:
                pending.set_exception(exc)
                raise
        return pending.result()

    def discover(method, *args):
        try:
            return once(method, *args)
        except (RuntimeError, ValueError, OSError, TimeoutError):
            result["errors"].append(f"Could not refresh {method} for {args[0]}. Check GitHub access.")
            return None

    if github:
        for branch in branches:
            changes = discover("pushes", branch, limit)
            if not changes:
                unavailable.add(branch)
            for i, head in enumerate(changes or []):
                key = register(dict(head, is_tip=i == 0, origin="event" if head.get("event_id") else "tip"))
                if i == 0:
                    pinned.add(key)
        for sha in shas:
            head = discover("commit", sha)
            if head:
                pinned.add(register(dict(head, origin="commit")))
            else:
                unavailable.add(sha)
        for n in prs:
            pr = discover("pr", n)
            if pr:
                known[n] = pr
                register(dict(sha=pr["head"], branch=pr["branch"], time=pr["time"],
                              subject=pr["subject"], origin="pr"), n)
            else:
                missing_pr.add(n)
    for key, prev in old.items():
        if github and key not in sources:
            sources[key] = {k: prev.get(k) for k in ("key", "sha", "branch", "subject", "time",
                                                    "explicit_pr", "event_id", "origin")}
        if prev.get("number"):
            links.setdefault(key, prev["number"])
    for head in sources.values():
        check(valid_sha(head["sha"]), "Invalid push identity")

    def follow(head):
        sha = head["sha"]
        prev = old.get(head["key"], {})
        item = dict(head, sha=sha, release=sha, number=links.get(head["key"]), pr=None,
                    errors=[], history=prev.get("history", [])[:], checked=at)
        if (head["branch"] in unavailable or sha in unavailable or item["number"] in missing_pr):
            item["errors"].append("Could not confirm the latest revision. Refresh before acting.")
        if github:
            try:
                if item["number"] is None:
                    candidates = once("associated", sha)
                    if len(candidates) == 1:
                        item["number"] = candidates[0]
                    elif candidates:
                        item["errors"].append("Several PRs match. Track a specific PR in its own output directory.")
                n = item["number"]
                if n:
                    review = known.get(n) or once("pr", n)
                    item["pr"] = review
                    if review["head"] == sha and review["merged"]:
                        check(valid_sha(review["merge_sha"]) and timestamp(review["time"]), "Missing merge or date")
                        item["release"] = review["merge_sha"]
            except (OSError, RuntimeError, ValueError, TimeoutError):
                item["errors"].append("PR lineage unavailable. Verify the head and merge commit.")
        def collect(rev):
            live = empty()
            if github:
                try:
                    live = once("inspect_sha", rev)
                except (RuntimeError, ValueError, OSError, TimeoutError):
                    live["errors"].append("Checks and deployment data unavailable.")
            receipt_key = rev, None if github else head.get("event_id")
            combined = combine(live, receipts.get(receipt_key, empty()))
            # A rerun may finish late. Use creation, never completion, to bind a push.
            lower = timestamp(head["time"]) if head.get("event_id") or not github else None
            pr = item.get("pr")
            merged = pr and pr["merged"] and pr["head"] == sha and rev == item["release"]
            branch = pr["base"] if merged else head["branch"]
            if merged:
                lower = max(lower or "", timestamp(pr["time"]))
            later = [timestamp(x["time"]) for x in sources.values()
                     if github and head.get("event_id") and x.get("event_id")
                     and x["sha"] == sha and x["key"] != head["key"]
                     and timestamp(x["time"]) >= timestamp(head["time"])]
            upper = min(later, default=None)
            if upper and upper == timestamp(head["time"]):
                combined["errors"].append("Repeated SHA at the same time. Push attribution is ambiguous.")
            for kind in ("runs", "deployments"):
                def relevant(row):
                    created = timestamp(row.get("created") or row["time"])
                    if (lower and created < lower) or (upper and created >= upper):
                        return False
                    if branch and row.get("branch") and row["branch"] != branch:
                        return False
                    return True
                combined[kind] = [r for r in combined[kind] if relevant(r)]
            return combined
        item["source"] = collect(sha) if sha != item["release"] else None
        item["evidence"] = collect(item["release"])
        if item["source"] and item["source"]["errors"]:
            item["errors"].append("Some pre-merge evidence is unavailable.")
        item["status"], item["next"] = summarize(item, target)
        history = item["history"]
        signature = [item["status"], item["release"], item["number"]]
        for view in [item["source"], item["evidence"]]:
            if view:
                for stage in ("runs", "deployments"):
                    signature.append(sorted((r.get("key", r["name"]), str(r["id"]),
                                             r.get("attempt", 1), r["state"]) for r in view[stage]))
        fingerprint = hashlib.sha256(json.dumps(signature).encode()).hexdigest()
        if not history or history[-1]["key"] != fingerprint:
            evidence = item["evidence"]
            rows = evidence["runs"] + evidence["deployments"]
            detail = [r["name"] + " " + r["state"] for r in rows if r["state"] != "success"]
            if not detail and rows:
                detail.append(f"{len(rows)} successful checks or deployments")
            history.append(dict(time=at, status=item["status"], key=fingerprint,
                                release=item["release"], number=item["number"],
                                summary=", ".join(detail[:3])[:200]))
        item["history"] = history[-40:]
        return item

    ordered = sorted(sources.values(), key=lambda v: timestamp(v["time"]), reverse=True)
    # Explicit selections always get a slot. Other observations are a rolling window.
    pinned.update(key for key, n in links.items() if key in sources and n in known
                  and known[n]["head"] == sources[key]["sha"] and sources[key].get("explicit_pr"))
    ordered.sort(key=lambda h: h["key"] not in pinned)
    cap = max(limit, len(pinned))
    if not github:
        cap = len(ordered)
        check(cap <= 100, "Limit offline snapshots to 100 changes")
    selected = ordered[:cap]
    if workers == 1 or (workers > 1 and len(selected) <= 1):
        # The demo, serial runs and single changes need no extra threads.
        result["changes"] = [follow(h) for h in selected]
    else:
        # Start distinct commits before aliases so a repeated SHA cannot occupy
        # every worker waiting for one remote read. Preserve the requested order.
        first_by_sha = {}
        for h in selected:
            first_by_sha.setdefault(h["sha"], h["key"])
        queue = sorted(selected, key=lambda h: h["key"] != first_by_sha[h["sha"]])
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = {h["key"]: pool.submit(follow, h) for h in queue}
            result["changes"] = [jobs[h["key"]].result() for h in selected]
    available = {r for item in result["changes"] for r in (item["sha"], item["release"])}
    if any(sha not in available for sha, _ in receipts):
        result["errors"].append("Some receipts have no selected revision. Check selectors and rolling limits.")
    result["changes"].sort(key=lambda x: timestamp(x["time"]), reverse=True)
    return result


def render(snapshot, refresh=0):
    visible = {k: v for k, v in snapshot.items() if k != "config"}
    encoded = json.dumps(visible, allow_nan=False).replace("<", "\\u003c")
    template = ROOT / "tools" / "templates" / "pipeline.html"
    document = template.read_text(encoding="utf8").replace("__INTERVAL__", str(refresh))
    runtime = document.split("<script>", 1)[1].split("</script>", 1)[0]
    digest = base64.b64encode(hashlib.sha256(runtime.encode()).digest()).decode()
    return document.replace("__SCRIPT_DIGEST__", digest).replace("__SNAPSHOT__", encoded)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--demo", action="store_true")
    src.add_argument("--repo", help="OWNER/REPO on GitHub.com")
    src.add_argument("--offline", help="OWNER/REPO from a trusted receipt file without GitHub requests")
    parser.add_argument("--branch", action="append", default=[])
    parser.add_argument("--pr", type=int, action="append", default=[])
    parser.add_argument("--sha", action="append", default=[])
    parser.add_argument("--target", default="production")
    parser.add_argument("--feed", type=Path)
    parser.add_argument("--out", type=Path, default=Path("reports/pipeline"))
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--watch", type=int, metavar="SECONDS")
    parser.add_argument("--cycles", type=int, default=30)
    args = parser.parse_args(argv)
    repo = args.repo or args.offline or "example/checkout"
    check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*", repo), "Use OWNER/REPO")
    check(name(args.target) and 1 <= args.limit <= 20 and 1 <= args.workers <= 4, "Check target, limit or workers")
    check(len(args.pr) + len(args.sha) <= 20 and len(args.branch) <= 5 and all(x > 0 for x in args.pr)
          and all(valid_sha(x) for x in args.sha), "Use positive PR numbers and full lowercase commit IDs")
    check(args.repo or not (args.pr or args.sha or args.branch), "GitHub selectors require --repo")
    check(not args.offline or args.feed, "An offline run needs --feed")
    check(not args.demo or not (args.feed or args.watch), "Demo takes no feed or watch interval")
    check(args.watch is None or 30 <= args.watch <= 3600, "Use a 30–3600 second watch interval")
    check(1 <= args.cycles <= 480, "Use 1–480 cycles")
    mode = "demo" if args.demo else "github" if args.repo else "offline"
    branches = args.branch or (["main"] if args.repo and not args.pr and not args.sha else [])
    github = None
    if args.repo:
        from tools import tracker_github as github
        for branch in branches:
            github._branch(branch)
        check(len(set(branches)) == len(branches) and len(set(args.pr)) == len(args.pr)
              and len(set(args.sha)) == len(args.sha), "Remove duplicate selectors")
    out = args.out
    out.mkdir(parents=True, mode=0o700, exist_ok=True)
    path = out / "state.json"
    config = dict(branches=branches, prs=args.pr, shas=args.sha, limit=args.limit,
                  feed=hashlib.sha256(str(args.feed.resolve()).encode()).hexdigest() if args.feed else None)
    if args.feed:
        check(args.feed.resolve() not in {x.resolve() for x in [path, out / "index.html", out / ".watch.lock"]},
              "Keep input receipts separate from the output files")
    with (out / ".watch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = blank(repo, args.target, mode)
        if path.exists():
            state = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique_fields)
            check((state["version"], state["repo"], state["target"], state["mode"], state.get("config")) ==
                  (1, repo, args.target, mode, config), "Different monitor here. Choose a new --out directory.")
        else:
            check(not (out / "index.html").exists(), "Use an empty report directory")
        total = args.cycles if args.watch else 1
        last_written = None
        try:
            for i in range(total):
                if args.demo:
                    state = demo()
                else:
                    state = observe(state, github, branches, args.pr, args.sha, args.limit, args.workers, args.feed)
                state["config"] = config
                save(path, json.dumps(state, ensure_ascii=True, indent=2))
                last_written = state
                save(out / "index.html", render(state, args.watch if i+1 < total else 0))
                print("Open", out / "index.html", "•", state["updated"], flush=True)
                for item in state["changes"]:
                    print(item["sha"][:10], item["status"], flush=True)
                for error in state["errors"]:
                    print(error, file=sys.stderr)
                if i+1 < total:
                    time.sleep(args.watch)
        except (KeyboardInterrupt, ValueError, TypeError, KeyError, RuntimeError, OSError):
            # Stop reloading a dead monitor. Save only an already completed observation.
            if last_written is not None and args.watch:
                save(out / "index.html", render(last_written))
            raise
        return 1 if state["errors"] or any(x["status"] == "Incomplete" for x in state["changes"]) else 0


def demo():
    """Exercise the same lifecycle and transition reducer with synthetic observations."""
    revisions = ["9c21ba7", "1ea7285", "f013af9", "fc281cd", "78ac319", "c131a95"]
    shas = [(s + s * 5)[:40] for s in revisions]
    merged = "ab8926ef" * 5
    branches = ["fix/export", "main", "main", "feature/receipt", "main", "fix/export"]
    titles = ["Preserve Unicode in CSV exports", "Reduce checkout retries", "Add delivery window hints",
              "Include tax lines on receipts", "Update order confirmation copy", "Handle whitespace in exports"]
    def at(minute):
        return f"2026-12-10T15:{minute:02}:00Z"

    class Fixture:
        step = 0

        @staticmethod
        def pushes(repo, branch, limit):
            return [dict(sha=sha, subject=titles[i], branch=branches[i], time=at(16 - i*3), event_id=str(8106-i))
                    for i, sha in enumerate(shas)]

        @staticmethod
        def associated(repo, sha):
            return {shas[0]: [219], shas[3]: [218], shas[5]: [219]}.get(sha, [])

        @staticmethod
        def pr(repo, number):
            is_merge = number == 218 and Fixture.step >= 2
            return dict(head=shas[3] if number == 218 else shas[0], merged=is_merge, base="main",
                        closed=is_merge, merge_sha=merged if is_merge else None, time=at(21))

        @staticmethod
        def inspect_sha(repo, sha):
            evidence = empty()
            step = Fixture.step
            if step == 0 or sha == shas[4]:
                return evidence

            def row(name, state, at_minute):
                return dict(id=at_minute, name=name, state=state, time=at(at_minute), url="")
            evidence["runs"] = [row("Style & types", "success", 17),
                                row("Integration tests", "running" if step == 1 else
                                    "failure" if sha == shas[0] else "success", 18 if step == 1 else 22)]
            if step >= 2 and sha in (shas[1], shas[2], merged):
                # Distinct release attempts keep their IDs as the provider updates status.
                attempt = (shas[1], shas[2], merged).index(sha)
                evidence["deployments"] = [row("staging", "success", 24 + attempt)]
                state = "waiting" if sha == shas[1] else "running" if sha == shas[2] or step == 2 else "success"
                event = row("production", state, (28 if step == 2 else 31) + attempt)
                event["id"] = 31 + attempt
                evidence["deployments"].append(event)
            return evidence

    state = blank("example/checkout", "production", "demo")
    for i, minute in enumerate([16, 20, 30, 36]):
        Fixture.step = i
        state = observe(state, Fixture, branches=["main"], limit=10, workers=1, at=at(minute))
    return state


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("Stopped. Last snapshot remains on disk.")
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as exc:
        sys.exit("Tracker stopped. " + ascii(str(exc)))
