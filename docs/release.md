# Plan a release and open issues

Imagine showing the change to a colleague in staging. Start with the action they will take and the result they should see. Work backwards to the smallest changes you can reverse independently.

Record those changes in a JSON file. The planner orders the work, prepares GitHub issues for review and checks for prior publication. A person chooses what belongs in the release.

## Try the example

From the repository root, Python 3.11 or newer is enough for the preview.

```sh
python3 tools/release.py examples/release.json
python3 tools/release.py examples/release.json --limit 1 --json
```

The [example](../examples/release.json) has two waves.

| Wave | Team | Ticket | Why it can start |
|---|---|---|---|
| 1 | A | `blank-names` | The existing greeter can be exercised independently. |
| 1 | B | `walkthrough` | A human can document the current named-user journey in parallel. |
| 2 | B | `staging-check` | It needs the fallback from A and edits the same file as the walkthrough. |

Wave numbers describe possible concurrency. The planner opens selected issues together, including future work, and leaves them unlabelled. A wave does not grant permission to start development. Check that every predecessor closed as completed and a reviewer is available before approving an issue. The two documentation tasks remain human-owned under the sample policy.

## Publish one pilot issue

Use a private GitHub.com sandbox containing the greeter example and an authenticated GitHub CLI. The GitHub account needs repository metadata access and Issues read access for reconciliation, plus Issues write access to publish. Point your local factory policy to the same repository. Check that the release file contains no confidential data or unintended mentions. Live issue creation may notify GitHub subscribers.

```sh
repo=OWNER/PRIVATE-REPO
python3 tools/release.py examples/release.json --repo "$repo" --limit 1 --json
```

Review the exact title, scope, acceptance criteria and rollback in that output. Confirm the target and outcome with the service owner. Then run the write command once.

```sh
python3 tools/release.py examples/release.json --repo "$repo" --limit 1 --publish
```

In [Inspect the issue](runbook.md#1-inspect-the-issue), skip the publication command and set `N` to the issue number you just received. For the first ticket, keep the tests read-only and review the held-out acceptance check. Only a human should add `factory:ready` after design approval. An issue's list of planned files cannot expand the policy's editable paths.

Omit `--limit 1` to select the whole release. The limit counts the scheduled prefix, including matching existing tickets. Repeating the same command therefore selects the same work. Without `--repo`, everything runs offline. With `--repo` alone, the tool reads GitHub. Only `--repo` together with `--publish` can create issues.

## Write a plan

Copy the example to a local file such as `pilot-release.local.json`. Keep the top-level keys and every field in each item. Reject unknown fields and duplicate IDs during review.

| Field | Decision |
|---|---|
| `release` | Stable, unique slug for the release in this repository. |
| `teams` | Map each team slug to the number of changes it can verify concurrently. Start with one per team. |
| `items[].id`, `team`, `title` | Give each change a stable ID, one owning team and a short customer-facing title. |
| `paths` | List exact repository-relative files expected to change. Exclude read-only context. Globs and directory reservations are unsupported. |
| `depends_on` | List prerequisite item IDs in this release. Use an empty array when independent. |
| `outcome`, `acceptance`, `rollback` | State observable behavior, list one-line checks including a counterexample, and identify who will reverse the change and how. |

Use lowercase letters, digits and single hyphens for slugs, starting with a letter, at most 40 characters. Put each text value on one line. Preview with `--json` to inspect generated Markdown. Unresolved references display as `pending(id)` only during preview. Publication resolves them to same-repository issue numbers.

The planner walks the items in declaration order. For each wave it takes ready items while each team has capacity and each file is free. An earlier scheduled writer of the same case-folded file path becomes an additional prerequisite. This also covers replacing a file with a directory. A hotfix to `src/notify` and a change to `src/notify/templates.py` run in separate waves. A change to `src/notify_helpers.py` can proceed independently. Check the intended migration order and declare it explicitly if it matters.

Capacity alone does not create a permanent dependency. Explicitly declare API, schema, environment or rollout dependencies because a file comparison cannot infer those. Cycles, unknown IDs, excessive fan-in above ten and oversized issue bodies stop publication. For overlapping releases, [compare worktree declarations](worktrees.md#compare-plans-across-clones) where available.

## Resume safely

Use one publisher per release. The tool scans open and closed issues, ignoring pull requests. It matches the stable title prefix or hidden identity marker and compares the whole planned title and body before creating missing issues. It never overwrites edits, reopens tickets, assigns people or applies labels. Keep discussion in comments to preserve the original contract.

After a timeout or interruption, inspect GitHub and rerun the read-only command. An existing match will be reused, including a closed one with a completed reason. An issue closed without completion or a conflict stops the run so the owner can reconcile edited or duplicate issues and confirm the intended release version. If both identifiers are removed or a ticket was deleted, inspect the original release manually. Concurrent publishers can race because GitHub issue creation has no atomic uniqueness guarantee.

Run `python3 -m unittest -v tests.test_release` to exercise offline planning, precedence, retries and the simulated GitHub transport.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
