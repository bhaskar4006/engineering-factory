# Trace a push through deployment

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

A developer pushes a fix. The tests pass, the pull request merges, and a colleague wants to know whether customers have it yet. The answer lives in the history of a particular revision.

This read-only tracker opens a workstream for each observed push or selected revision. Follow the pull request through merge, identify what the pipeline tested and find the deployment for the intended environment. The local HTML report works offline. The demo needs no server, webhook or model.

## Try the delivery board

From the Engineering Factory root, on Linux or macOS with Python 3.11 or later, run the following.

```sh
python3 tools/pipeline.py --demo --out reports/tour
```

Open reports/tour/index.html in a browser. Or download and open [the ready-made example](../examples/pipeline/demo.html) locally.

1. Search for `#219`. Open the failed revision in a separate tab. In the first tab pick the earlier revision. Explain why a newer head makes the earlier one Superseded.
2. Clear the search and choose Deployed. PR 218 starts at `fc281cdfc` and deploys `ab8926efa`. The report shows separate evidence for each revision. A squash merge often changes the SHA.
3. Clear the filter. Look at Waiting. The staging deployment succeeded. The production gate still needs its owner. A successful build alone gives no evidence of deployment.
4. Compare No evidence with Failed. The first needs a source or correlation check. The second has an observed failure to investigate. The example uses synthetic records throughout.

Keep the right push in view. Select a card to pin its workstream in the URL fragment. Search by PR, branch, title, SHA, push ID or exact workstream key. Two pushes of the same SHA can have different outcomes. For example, `Push 8106` finds the current export workstream. The search text stays out of the address.

When a watch refresh changes the selected push’s status, the details stay on that push even if the list filter now excludes it. Use Show in list to clear the filters. If the push ages out, the page shows a missing selection. Show latest clears it. Deliberately editing a filter that excludes the selected row releases its pin. To keep following one push, keep it in a separate tab and filter in the first tab.

If a managed browser blocks downloaded HTML, use an approved local viewer. For the synthetic example alone, you can run `python3 -m http.server 8000 --bind 127.0.0.1 --directory examples/pipeline`, visit `http://127.0.0.1:8000/demo.html` and stop the server with Ctrl+C when finished. Keep live and private reports out of that directory.

## Watch one real change

Use an approved GitHub.com identity with read access to repository metadata, contents, pull requests, Actions, checks, commit statuses and deployments. Confirm the repository and environment. Keep the output on a private local disk. Substitute real values for the uppercase placeholders and the sample number.

```sh
gh auth status
python3 tools/pipeline.py --repo OWNER/REPO --pr 42 --target production --out reports/pr-42
```

For a release window, repeat that command with a bounded watch. Keep the terminal open.

```sh
python3 tools/pipeline.py --repo OWNER/REPO --pr 42 --target production \
  --out reports/pr-42 --watch 90 --cycles 20
```

The first observation runs immediately. Subsequent rounds start after a 90-second pause following the previous round. The HTML reloads while the watcher is active. Open in separate tab pins a specific revision, including its push identity where known. The old tab stays on the old revision if the PR gets another commit. Open the new head from the main board. Stop with Ctrl+C. Check the printed time before acting. A saved report can outlive its process.

After a normal `factory.py draft`, copy the printed tracker command if you need it. The draft never starts a watcher. While you run a watch, the Python program updates the report. In the full checkout, ask `$factory-monitor reports/pr-42` in Codex or `/factory-monitor reports/pr-42` in Claude Code or regular Kiro for a reading of the saved snapshot. Each request reads one file once.

### When the queue works but the deployment is unverified

An identity can read pull requests and checks while lacking access to deployment history. Select the Incomplete card and inspect its warnings. On an explicit GitHub integration or token denial, the report names the affected read permission. For example, a `Deployments` warning covers both the deployment list and status history. A rate limit can also return 403, so an unexplained 403 alone does not trigger that advice.

Confirm which approved identity is active with `gh auth status`. Use an identity that already has the required read access for that repository, or ask the release owner for the exact revision's [trusted export](#other-pipelines-and-durable-push-records) and inspect it separately in offline mode. A supplemental feed does not erase a failed GitHub read. Keep the result unresolved until the source can be checked. A repository with no deployment process can simply use its normal tests and skip the watch.

## Watch a release or pin a commit

```sh
python3 tools/pipeline.py --repo OWNER/REPO --branch main --branch release \
  --limit 8 --workers 2 --target staging --out reports/train
python3 tools/pipeline.py --repo OWNER/REPO --pr 42 --pr 57 --out reports/two-prs
python3 tools/pipeline.py --repo OWNER/REPO --sha FULL_LOWERCASE_40_CHARACTER_SHA \
  --target github-pages --out reports/pages
```

| Choice | Behavior |
|---|---|
| No selector | Observe `main`. Set `--branch` explicitly for a different default branch. |
| `--branch` | Read recent push events and reconcile the current branch tip. Up to five branches. |
| `--pr` | Track the named PR's current head. Preserve earlier heads while they fit in the rolling window. |
| `--sha` | Select an exact commit. Use the full lowercase Git SHA. Up to 20 PR and SHA selectors combined. |
| `--limit` | Keep 1–20 recent workstreams, five by default. Each branch tip and explicit PR head or SHA still gets a slot. |
| `--workers` | Choose 1–4 observers. The default follows up to three changes at once. Use `--workers 1` to run on the calling thread. A single change always runs on that thread. |
| `--watch` and `--cycles` | Use a 30–3,600 second pause and 1–480 rounds. With watch enabled the default is 30 rounds. Without watch the command runs once. |
| `--out` | One directory per repository, selectors, target, limit and receipt path. Use a fresh path when these change. Avoid simultaneous writers. |

Start with one PR. When several selectors refer to the same revision, their tabs stay separate. They share one collection of CI and deployment evidence for that SHA in the current observation. A read failure is shared too. The next refresh starts fresh, including a retry of any missing source. Independent revisions can still use separate workers.

For example, a branch, a PR and a manually pinned commit can all point to one PR head. After a squash merge, they need evidence for two revisions, the head and the merge. A [controlled test](../tests/test_pipeline.py) counted six revision checks before sharing reads and two afterward. Each revision check can make several requests. The reduction depends on selector overlap.

A typical poll reads the PR and four sources per SHA, plus environment status calls. Large histories, multiple observers and repeated polling consume [API quota](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api). Use a longer pause and a smaller selection when necessary. If access is denied, resolve the missing read or stop. The observer has no need for a credential with deployment authority.

## What the evidence means

- Identity. The [repository events feed](https://docs.github.com/en/rest/activity/events#list-repository-events) can lag and expose only a recent window. The observer examines up to 300 events, ignores branch deletions and also checks the current tip. An event covers the last commit of a push. A tip fallback uses commit time and is labeled separately. A PR selector uses PR update or merge time. Pin an intermediate commit with `--sha`. For a complete ledger, keep durable records at the source and use the receipt route below.
- Lineage. A unique same-repo PR with the exact head SHA can be associated automatically. Several possible PRs are ambiguous. Select one explicitly. A real merged PR switches to its reported merge SHA for release evidence. The pre-merge data stays visible. Closed, superseded and unmerged heads cannot earn a deployed verdict. A later cherry-pick, release build from another SHA, artifact promotion or cross-repository deployment requires separate trace evidence. The observer never guesses from a matching title.
- Checks. The observer reads [workflow runs](https://docs.github.com/en/rest/actions/workflow-runs), checks and legacy commit statuses. Scheduled workflows are excluded. Reruns keep their attempt number. A failing, cancelled or pending job can keep the overall change from being clear even if a specific environment shows success. Missing checks and missing permissions have distinct displays.
- Deployments. The newest deployment ID for each environment and the newest status ID for that deployment determine the observation. Only a successful matching target counts. GitHub deployments must represent a durable deploy task. A restart, transient preview, superseded release or pre-merge record is insufficient. A production name with an explicit non-production flag requires investigation. Check the [deployment records](https://docs.github.com/en/rest/deployments/deployments) when target names differ.
- Scope. Green records show what the provider reported for that revision at the observation time. They cannot prove current traffic, application health, required review, complete pipeline coverage, artifact identity or rollback readiness. Check the deployed artifact, exercise the user journey and compare health with the service owner's thresholds. Record the recovery action and owner.
- Limits. Capped or inconsistent API responses, failed reads and ambiguous evidence produce warnings. Up to three 100-row pages per CI or deployment source, 12 environments and fewer than 100 statuses per deployment are supported. Only the last 40 observed transitions are kept per workstream. Brief changes between polls may be invisible.

## When the deployed commit differs from the source

A release job can publish generated files or deploy a configuration commit in another repository. The source and destination then need separate workstreams. Observe each exact revision. For two repositories, give each watcher its own directory. Leave the source state alone until the release system supplies the missing evidence.

In a [real deployment example](appendix.md#why-the-release-revision-matters), the merged pull request and deployed site had different commits. A successful site update alone could not confirm whether that change had shipped.

For your own release, compare two records in the existing release system.

1. Build record. Verify the approved builder and workflow, repository, exact checkout revision, run and attempt. For a merged PR, check the release SHA. Identify the output component and immutable digest in its [build provenance](https://slsa.dev/spec/v1.2/build-provenance). Use the service owner’s approved verifier. If the project publishes [GitHub artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations), the [official verification command](https://cli.github.com/manual/gh_attestation_verify) supports repository, signer workflow and source digest constraints. Check the local CLI version and policy first.
2. Rollout record. Confirm the actual destination, component, deployment ID, success time and digest of the artifact installed there. Compare like with like. A mutable tag is insufficient. A [multi-platform image index and its platform-specific image](https://docs.docker.com/dhi/explore/security-concepts/digests/) have different digests. Verify the corresponding manifest entry before making a connection.

If a record is missing, ask the release owner for it. Never manufacture a source deployment using a destination timestamp or use the Git revision of a deployment configuration as an image digest. Keep health evidence on the revision and component the telemetry actually measured. The tracker cannot authenticate attestations or infer artifact lineage.

## Other pipelines and durable push records

Use a trusted exporter from your own CI. Keep its cumulative JSON Lines file private. Try the [local example](../examples/pipeline/receipts.jsonl) first.

```sh
python3 tools/pipeline.py --offline example/checkout --feed examples/pipeline/receipts.jsonl \
  --out reports/offline
```

It should show a gate waiting on `1111111111` and deployment success on `2222222222`. Use UTF-8 and one JSON object per line. Export trusted events only. This input is declarative and has no authentication or signature verification of its own.

| Kind | Required keys in addition to `kind`, `repo`, `sha`, `time` |
|---|---|
| `push` | `branch`, `subject`. Required for each offline change. A repeated SHA needs a distinct `push_id` on each push and its corresponding CI and deployment records. |
| `ci` | `name` of the check, positive integer `attempt`, `state` |
| `deploy` | `name` of the environment, positive integer `attempt`, `state` |

Use UTC ISO 8601 timestamps or explicit offsets. Keep one repository per file and the full lowercase SHA. Use a stable check name per provider. States are `pending`, `running`, `waiting`, `success`, `failure`, `cancelled`, `skipped`, `inactive` or `unknown`. Use positive integer attempts smaller than 2⁵³. Highest attempt wins, then the newest time. Conflicting duplicate states at the same attempt and time stop the import. Every offline receipt must follow its own push, even when a later attempt supersedes it. Use a regular file without a symbolic link. Write a complete temporary file and rename it into place. Rotate at 5 MB or 100 offline pushes.

For a live GitHub PR whose external CI is missing from GitHub, use `--repo OWNER/REPO --pr 42 --feed reports/ci.local.jsonl`. Supply CI or deployment lines only, without `push_id`. Bind post-merge evidence to the actual release SHA. Keep the supplement scoped to monitored commits. Unmatched receipts raise a warning. Two sources claiming the same target result in Incomplete. Pick one authoritative target feed.

### Identify the source of a success

GitHub + receipts means the current report combines GitHub results and imported events. Look beside the target success time for GitHub deployment or Exported receipt. A check from an external CI system can accompany a deployment reported directly by GitHub. The individual rows label receipt attempts separately from GitHub IDs. Inspect the actual rollout in the named system. The source label does not authenticate a file.

## Retain only what you need

`state.json` holds the current workstreams and recent transitions. The standalone `index.html` embeds all changes, including titles, branches and GitHub metadata. The search box and filters are visual aids. Treat both files as private. The lock prevents simultaneous refreshes of the same report. Preserve an earlier snapshot separately before rotating or changing selections.

Exit 0 means the final observation completed without collection or completeness errors. A reported Failed change can still have exit 0. Inspect the recorded status. Exit 1 indicates a collection problem or invalid run. Never wire this command directly to merge or production approval.

## After a successful deployment

Return to PR 218. A customer could still get a receipt after the rollout. Some requests now took too long. That distinction is easy to miss if the investigation ends with a successful deployment.

Follow the [two-report walkthrough](tutorial.md#monitor) to see deployment 33 and the later service concern. The [service check](canary.md) compares a fixed interval with a concurrent control. Its optional receipt can be selected explicitly with `factory-monitor`. The tracker never starts a service check, and the skill never controls a rollout.


## Verify the tab behavior

With Playwright for Python and Chromium already installed, run `python3 benchmarks/tracker_ui.py` from the factory root. This optional test uses a synthetic page in memory with networking disabled. It follows two pushes of the same SHA through a retry, restored filters, separate tabs and retention. An expired selection must show a warning. The test also checks that an unrelated deployment stays separate and that the deployment time survives a later observation. The ordinary offline suite does not require a browser.
