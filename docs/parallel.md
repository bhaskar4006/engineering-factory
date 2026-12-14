# Run independent builds side by side

Once two changes have independent owners, files and acceptance checks, waiting for one to finish may achieve very little. For interactive work, [try two projects in parallel](parallel-work.md). Give each change [its own Git worktree](worktrees.md) and a tab in [Herdr](herdr.md). Inside a project, the [eight-skill diagram](images/eight-skills.png) shows how two agents can investigate the same goal.

For a batch of approved issues, the steps below prepare local changes and test results without opening an editor.

Start with one successful [private pilot](runbook.md) before running a live batch. Once both designs have been independently reviewed, a developer can prepare two unrelated candidates in parallel. If reviews are waiting, finish those before feeding the queue. Keep research on separate, bounded questions and use [the offline lab](lab.md) for historical traces.

## Rehearse without credentials

Run from the harness root. Choose a fresh output directory on every attempt.

```sh
python3 tools/parallel.py demo --out runs/batch-demo
python3 -m unittest -v tests.test_parallel
```

The demo launches two isolated copies of `factory.py demo`. Both exercise the same trusted greeting fixture, including blank and padded names. Generation and review are simulated. The tests and evidence files are real. The demo passes no parent environment variables to the child processes, needs no Docker or API credentials and cannot publish. A passed test never clears a program dependency or marks work done.

## Prepare a real batch

Before combining work on separate branches of the same repository, consider a file that became a directory. A writer of `src/notify` conflicts with a reader or writer of `src/notify/templates.py`. A file named `src/notify_helpers.py` can proceed separately. Batch preview rejects the overlapping inputs. For work spread over different checkouts, [compare the worktree declarations](worktrees.md#compare-plans-across-clones).

Pick unrelated, low-risk issues from one ready wave. Keep each policy and its holdout in a trusted local folder. A private repository, an approved model provider, a pinned Docker image present locally and read access to GitHub are needed for each live build. Review what will be transmitted under the [data boundary in the runbook](runbook.md).

For instance, put two policies beside `batch.local.json`. One could cover a display fallback in the welcome service. The other could cover a reversible formatting fix in the export service. Complete the human design review, confirm each `factory:ready` label and run individual plans.

```sh
python3 factory.py --policy welcome.local.json plan 17
python3 factory.py --policy export.local.json plan 24
```

Write the manifest with the following shape. Policies must use relative JSON paths inside the manifest's directory. Each task ID is a lowercase slug, at most 40 characters.

```json
{
  "workers": 2,
  "request_limit": 6,
  "tasks": [
    {"id": "greet-blank", "policy": "welcome.local.json", "issue": 17, "approval": null},
    {"id": "contract", "policy": "export.local.json", "issue": 24, "approval": null}
  ]
}
```

First run `python3 tools/parallel.py batch.local.json`. This local preview validates configuration, capacity and conflicts. It reads no remote issues and spends no money. The reported request ceiling describes the proposed live run. Review the scope, holdout and inputs of each individual plan, then replace each `null` with its reviewed 64-character SHA-256 in quotes. The live child rechecks the fingerprint, labels, dependency completion, base and policy before making a model call. A digest identifies reviewed data. It does not authenticate a reviewer.

```sh
python3 tools/parallel.py batch.local.json --run --out runs/batch-01
```

Each worker only invokes `factory.py build`. A passed candidate still needs diff and evidence inspection, independent human review, CI and release judgment. Drafting is a separate deliberate operation in the [runbook](runbook.md). Re-plan outstanding work after another change moves the base.

## Controls and recovery

- Concurrency. Each batch accepts one to four workers. In one repository, the same issue cannot appear twice and one task cannot write any file another task reads or writes. Identical read-only context is fine. The check ignores case and treats different branches of one repository conservatively. Review indirect dependencies such as shared contracts yourself. Coordinate across developers because overlap detection is local to one batch.
- Cost. Reserve three factory invocations per issue, one builder and two reviews. Four tasks still need a request limit of at least 12 even with only two workers. The limit covers a single batch. Each [Claude Code invocation](claude-transport.md) may use multiple provider requests. It excludes GitHub reads, Docker work and later attempts. Actual cost depends on model choice and token usage. Set provider budgets separately. The dispatcher never repeats a failed build.
- Failure. On the first observed failure the pool stops dispatching. In-flight work can finish. Remaining items become `skipped`. Review `TASK.log`, `TASK/change.diff` and `TASK/evidence.json` where available. After interruption treat a `running` entry as unresolved and inspect artifacts before deciding to rerun. Correct the cause, re-plan only unfinished work, obtain new approvals and start a new directory. Earlier evidence is never overwritten.
- Tracking. Standard output contains one JSON object. Live and demo runs also replace `summary.json` atomically as work advances. It contains mode, worker count, budget, and one row per task with status, relative evidence path and evidence digest. After opening a draft, use the [pipeline tracker](pipeline.md) to follow its PR number. Keep summaries, logs and evidence private. Exit codes are 0 for preview or success, 1 for an incomplete batch and 2 for invalid input or setup failure.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
