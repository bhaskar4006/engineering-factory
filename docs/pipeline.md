# Trace a push through deployment

Open one workstream for each observed push or selected revision. Follow a known PR through merge, see which commit the pipeline actually tested, and inspect deployment records for a named environment. This is a **read-only observer**. It uses a pool of Python workers and a local HTML report. It needs no model, server, webhook or repository installation.

## Try the delivery board

From the Engineering Factory root, on Linux or macOS with Python 3.11 or later, run the following.

```sh
python3 pipeline.py --demo --out reports/tour
```

Open **reports/tour/index.html** in a browser. Or download and open [the ready-made example](../examples/pipeline/demo.html) locally.

1. Search for `#219`. Open the failed revision in a separate tab. In the first tab pick the earlier revision. Explain why a newer head makes the earlier one **Superseded**.
2. Clear the search and choose **Deployed**. PR 218 starts at `fc281cdfc` and deploys `ab8926efa`. The report shows separate evidence for each revision. A squash merge often changes the SHA.
3. Clear the filter. Look at **Waiting**. The staging deployment succeeded. The production gate still needs its owner. A successful build alone gives no evidence of deployment.
4. Compare **No evidence** with **Failed**. The first needs a source or correlation check. The second has an observed failure to investigate. The example uses synthetic records throughout.

If a managed browser blocks downloaded HTML, use an approved local viewer. For the synthetic example alone, you can run `python3 -m http.server 8000 --bind 127.0.0.1 --directory examples/pipeline`, visit `http://127.0.0.1:8000/demo.html` and stop the server with Ctrl+C when finished. Keep live and private reports out of that directory.

## Watch one real change

Use an approved GitHub.com identity with read access to repository metadata, contents, pull requests, Actions, checks, commit statuses and deployments. Confirm the repository and environment. Keep the output on a private local disk. Substitute real values for the uppercase placeholders and the sample number.

```sh
gh auth status
python3 pipeline.py --repo OWNER/REPO --pr 42 --target production --out reports/pr-42
```

For a release window, repeat that command with a bounded watch. Keep the terminal open.

```sh
python3 pipeline.py --repo OWNER/REPO --pr 42 --target production \
  --out reports/pr-42 --watch 90 --cycles 20
```

The first observation runs immediately. Subsequent rounds start after a 90-second pause following the previous round. The HTML reloads while the watcher is active. **Open in separate tab** pins a specific revision, including its push identity where known. The old tab stays on the old revision if the PR gets another commit. Open the new head from the main board. Stop with Ctrl+C. Check the printed time before acting. A saved report can outlive its process.

A normal `factory.py draft` prints the resulting PR URL and corresponding tracker command. It does not start the watcher. For an interactive [Claude Code](claude-code.md) explanation, run `/factory-monitor reports/pr-42` on an approved saved snapshot. The skill reads one report. The Python command does the monitoring.

## Watch a release or pin a commit

```sh
python3 pipeline.py --repo OWNER/REPO --branch main --branch release \
  --limit 8 --workers 2 --target staging --out reports/train
python3 pipeline.py --repo OWNER/REPO --pr 42 --pr 57 --out reports/two-prs
python3 pipeline.py --repo OWNER/REPO --sha FULL_LOWERCASE_40_CHARACTER_SHA \
  --target github-pages --out reports/pages
```

| Choice | Behavior |
|---|---|
| No selector | Observe `main`. Set `--branch` explicitly for a different default branch. |
| `--branch` | Read recent push events and reconcile the current branch tip. Up to five branches. |
| `--pr` | Track the named PR's current head. Preserve earlier heads while they fit in the rolling window. |
| `--sha` | Select an exact commit. Use the full lowercase Git SHA. Up to 20 PR and SHA selectors combined. |
| `--limit` | Keep 1–20 recent workstreams, five by default. Each branch tip and explicit PR head or SHA still gets a slot. |
| `--workers` | Use 1–4 concurrent observers, three by default. Each handles one change at a time. |
| `--watch` and `--cycles` | Use a 30–3,600 second pause and 1–480 rounds. With watch enabled the default is 30 rounds. Without watch the command runs once. |
| `--out` | One directory per repository, selectors, target, limit and receipt path. Use a fresh path when these change. Avoid simultaneous writers. |

Start with one PR. When several selectors refer to the same revision, their tabs stay separate. They share one collection of CI and deployment evidence for that SHA in the current observation. A read failure is shared too. The next refresh starts fresh, including a retry of any missing source. Independent revisions can still use separate workers.

For example, a branch, a PR and a manually pinned commit can all point to one PR head. After a squash merge, they need evidence for two revisions, the head and the merge. A [controlled test](../test_pipeline.py) counted six revision checks before sharing reads and two afterward. Each revision check can make several requests. The reduction depends on selector overlap.

A typical poll reads the PR and four sources per SHA, plus environment status calls. Large histories, multiple observers and repeated polling consume [API quota](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api). Use a longer pause and a smaller selection when necessary. If access is denied, resolve the missing read or stop. The observer has no need for a credential with deployment authority.

## What the evidence means

- **Identity.** The [repository events feed](https://docs.github.com/en/rest/activity/events#list-repository-events) can lag and expose only a recent window. The observer examines up to 300 events, ignores branch deletions and also checks the current tip. An event covers the last commit of a push. A tip fallback uses commit time and is labeled separately. A PR selector uses PR update or merge time. Pin an intermediate commit with `--sha`. For a complete ledger, keep durable records at the source and use the receipt route below.
- **Lineage.** A unique same-repo PR with the exact head SHA can be associated automatically. Several possible PRs are ambiguous. Select one explicitly. A real merged PR switches to its reported merge SHA for release evidence. The pre-merge data stays visible. Closed, superseded and unmerged heads cannot earn a deployed verdict. A later cherry-pick, release build from another SHA, artifact promotion or cross-repository deployment requires separate trace evidence. The observer never guesses from a matching title.
- **Checks.** The observer reads [workflow runs](https://docs.github.com/en/rest/actions/workflow-runs), checks and legacy commit statuses. Scheduled workflows are excluded. Reruns keep their attempt number. A failing, cancelled or pending job can keep the overall change from being clear even if a specific environment shows success. Missing checks and missing permissions have distinct displays.
- **Deployments.** The newest deployment ID for each environment and the newest status ID for that deployment determine the observation. Only a successful matching target counts. GitHub deployments must represent a durable deploy task. A restart, transient preview, superseded release or pre-merge record is insufficient. A production name with an explicit non-production flag requires investigation. Check the [deployment records](https://docs.github.com/en/rest/deployments/deployments) when target names differ.
- **Scope.** Green records show what the provider reported for that revision at the observation time. They cannot prove current traffic, application health, required review, complete pipeline coverage, artifact identity or rollback readiness. Check the deployed artifact, exercise the user journey and compare health with the service owner's thresholds. Record the recovery action and owner.
- **Limits.** Capped or inconsistent API responses, failed reads and ambiguous evidence produce warnings. Up to three 100-row pages per CI or deployment source, 12 environments and fewer than 100 statuses per deployment are supported. Only the last 40 observed transitions are kept per workstream. Brief changes between polls may be invisible.

## Other pipelines and durable push records

Use a trusted exporter from your own CI. Keep its cumulative JSON Lines file private. Try the [local example](../examples/pipeline/receipts.jsonl) first.

```sh
python3 pipeline.py --offline example/checkout --feed examples/pipeline/receipts.jsonl \
  --out reports/offline
```

It should show a gate waiting on `1111111111` and deployment success on `2222222222`. Use UTF-8 and one JSON object per line. Export trusted events only. This input is declarative and has no authentication or signature verification of its own.

| Kind | Required keys in addition to `kind`, `repo`, `sha`, `time` |
|---|---|
| `push` | `branch`, `subject`. Required for each offline change. A repeated SHA needs a distinct `push_id` on each push and its corresponding CI and deployment records. |
| `ci` | `name` of the check, positive integer `attempt`, `state` |
| `deploy` | `name` of the environment, positive integer `attempt`, `state` |

Use UTC ISO 8601 timestamps or explicit offsets. Keep one repository per file and the full lowercase SHA. Use a stable check name per provider. States are `pending`, `running`, `waiting`, `success`, `failure`, `cancelled`, `skipped`, `inactive` or `unknown`. Use positive integer attempts smaller than 2⁵³. Highest attempt wins, then the newest time. Conflicting duplicate states at the same attempt and time stop the import. Every offline receipt must follow its own push, even when a later attempt supersedes it. Use a regular file without a symbolic link. Write a complete temporary file and rename it into place. Rotate at 5 MB or 100 offline pushes.

For a live GitHub PR whose external CI is missing from GitHub, use `--repo OWNER/REPO --pr 42 --feed reports/ci.local.jsonl`. Supply CI or deployment lines only, without `push_id`. Bind post-merge evidence to the actual release SHA. Keep the supplement scoped to monitored commits. Unmatched receipts raise a warning. Two sources claiming the same target result in **Incomplete**. Pick one authoritative target feed.

## Retain only what you need

`state.json` holds the current workstreams and recent transitions. The standalone `index.html` embeds all changes, including titles, branches and GitHub metadata. The search box and filters are visual aids. Treat both files as private. The lock prevents simultaneous refreshes of the same report. Preserve an earlier snapshot separately before rotating or changing selections.

Exit 0 means the final observation completed without collection or completeness errors. A reported **Failed** change can still have exit 0. Inspect the recorded status. Exit 1 indicates a collection problem or invalid run. Never wire this command directly to merge or production approval.

## After a successful deployment

Run `python3 canary.py demo` to inspect the next decision for PR 218. The synthetic production rollout succeeded and a customer could still get a receipt. The slowest requests exceeded both latency limits. The [optional service check](canary.md) uses a fixed control and candidate window. It keeps missing observations, concerning results and verified deployment status separate. Nothing runs automatically.
