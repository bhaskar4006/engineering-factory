# One local Git worktree per task

A developer with an unfinished experiment can pick up a second change without putting away the first. [Start a project session](sessions.md) for a dedicated Git worktree and its coordinator.

The project session reserves the whole checkout with the single `writes` entry `"."` and an empty `reads` list. That marker conflicts with every other declared scope in this Git repository. It records intent without granting access or enforcing filesystem isolation.

Use two worktrees when a developer can make progress on independent changes. Each worktree has its own branch, working files and index. You can leave unfinished edits in one tab while running a check in the other. Keep each task small enough to review separately. If the queue is backed up, review an existing change first.

Git worktrees share the object database, refs, repository configuration and usually hooks. They do not provide security isolation. Use a trusted, fully cloned local repository on Linux or macOS, a recent Git with `worktree list --porcelain -z`, and Python 3.11 or newer. Check local filters and shell startup behavior before using a repository. Keep untrusted generated code inside the [isolated verifier](runbook.md).

## 1. Review the plan

Run from the harness root. This example targets the harness itself on local branch `main`. You can point `--repo` at a separate trusted checkout and supply a manifest for that project. Use the checkout root.

```sh
mkdir -p reports
python3 tools/worktrees.py plan examples/worktrees.json --repo . > reports/worktrees.json
cat reports/worktrees.json
```

The preview reads Git without creating branches or folders for the tasks. It names the exact starting commit, local branch and destination path for each task. The [example manifest](../examples/worktrees.json) splits a CSV export and a cost regression test. For a checkout named `engineering-factory`, the layout is as follows.

| Task | Local branch | Sibling directory |
|---|---|---|
| Queue export | `factory/csv-export` | `../engineering-factory.worktrees/csv-export` |
| Cost test | `factory/cost-rounding` | `../engineering-factory.worktrees/cost-rounding` |

Review the purpose, file scopes, destination paths and `base_sha`. Check that the local base already has the commits you intend to use. Uncommitted changes stay in the original checkout. This tool performs no fetch, pull, push, model invocation or scheduling. Its Git commands disable hooks and Git transport protocols. A normal command in your new tab can use the repository's configured hooks and other integrations.

## 2. Create the local branches and files

Replace the placeholder with the reviewed `approval` from the plan. The fingerprint covers the absolute checkout, base branch, pinned commit, ordered tasks, purpose, paths and branch names. It records what you inspected. It cannot establish who approved the work.

```sh
python3 tools/worktrees.py create examples/worktrees.json --repo . --approve 'REVIEWED_SHA256'
python3 tools/worktrees.py status examples/worktrees.json --repo . > reports/worktrees.json
cat reports/worktrees.json
```

Each branch starts at the same immutable commit. The command creates new branches without force or upstream tracking. A clean worktree can be reused only for its original task, including its purpose, ordered paths, base branch and starting revision. If the base or plan changed, inspect a fresh plan before proceeding. A status report is a snapshot. Recheck before relying on it.

<a id="3-use-one-tab-per-task"></a>

## 3. Open each task in its own working folder

For managed tabs, follow the [Herdr guide](herdr.md). Preview first. Opening tabs requires its own reviewed digest and all worktrees must be ready.

```sh
python3 tools/herdr.py preview reports/worktrees.json
python3 tools/herdr.py open reports/worktrees.json --approve 'REVIEWED_TAB_SHA256'
```

You can also open the two absolute `path` values in separate terminals. Confirm `git status --short --branch` in each. Tell the developer or interactive assistant the task purpose, declared files, counterexample and stop condition. Keep service ports, test databases and temporary outputs separate across tabs. Before review, compare each branch with the plan's starting commit, inspect out-of-scope edits and verify the combined behavior after integration.

[Parallel builds](parallel.md) run independently approved remote-issue snapshots through the harness. Opening local worktrees alone starts no builds.

## Plan your own work

Copy the example to `worktrees.local.json`. Supply a local branch name as `base` and one to twelve tasks. Use unique lowercase IDs of up to 40 characters, beginning with a letter and containing letters, digits or single hyphens. Keep `purpose` to one printable line of at most 240 characters.

- `reads` contains existing, read-only context. Multiple tasks may read the same file. For a research-only task, use an empty `writes` list.
- `writes` contains existing files or intended new files. Use exact repository-relative paths, up to 40 per list. Exclude globs, hidden paths, symlinks and submodule boundaries. Keep each file in only one list per task.
- The planner blocks two writers, a writer overlapping another task's input, and parent-versus-file conflicts. It folds case when comparing declarations. It cannot infer a shared service or interface, and these declarations do not restrict filesystem access. Sequence dependent changes separately.

### Coordinate with another developer

Two previews can both show a file as available. Only creation records the task. The creator rechecks active declarations across manifests in the same local Git repository. Suppose a teammate creates `quote-wire` to edit `quote.go` after you previewed `update-client`. A stale create request that reads or writes `quote.go` now stops. Two tasks can still read an unchanged contract. A different clone, ordinary Git worktree or undeclared edit is outside this check. Compare plans directly with the other developer.

Creation takes a brief advisory lock on the existing common Git directory. If another creator is running, let it finish and check status again. The lock needs a local filesystem with directory locking support. It does not block ordinary Git commands. Each new task stores its declaration and starting revision in an owner-only `factory-scope-v1.json` file beside that worktree's Git index. Keep purpose text and paths free of secrets. Nothing is added to tracked source or shared with a remote.

To investigate a conflict, run `git worktree list --porcelain`. From a task worktree, `git rev-parse --git-path factory-scope-v1.json` prints the local record path. Compare the original declaration with the proposed one. Keep existing tabs intact. A matching branch without a record, including a worktree from an earlier release, cannot be adopted automatically. Use that tab manually or coordinate a fresh task. If a record is damaged, preserve the work and recover the original declaration with its owner.

## Compare plans across clones

Use this only when several people are preparing changes in the same repository and might share an input or output. Agree on the repository and base revisions first. Compare the short input manifests people already use for planning. Keep them in approved private storage. A generated status report contains machine-specific paths and is the wrong input.

```sh
python3 tools/worktrees.py compare examples/worktrees.json examples/worktrees-peer.json
```

This example exits 1 on purpose. Of four tasks, `1/csv-export` plans to write `tools/dashboard.py` while `2/queue-research` reads it. The numbers identify the manifests in command order. Agree which revision the research measures. Run it against the original revision first if a baseline matters. The other two tasks can continue to read `tools/cost.py` together.

| Exit | Interpretation |
|---|---|
| 0 | No declared overlap or naming difference requires attention. Still check actual revisions and shared contracts. |
| 1 | Review overlapping pairs, repeated task IDs or different base branch names. Coordinate the affected tasks only. |
| 2 | The inputs could not be compared. Correct them before relying on the result. |

The check reads local manifests only, with 2–64 files, up to 12 tasks per file and 128 tasks across them. Each file must be regular, at most 512 KiB and valid on its own. Use a separate comparison for each repository. Names are case folded. A file and a file beneath a directory of the same name need attention, even on different branches. The report counts each pair once and gives the first conflicting path for up to 50 pairs. After resolving those, rerun to check for further overlaps. The output includes task IDs and relative paths. Keep it private.

This command creates no branches, reservations or reports on disk. It does not inspect Git history, identify an unreported edit or verify that two branches named `main` point to the same commit. Compare the `base_sha` values in your local plans. Shared services, test accounts, migrations and contract changes still need an owner. Use the [package map](architecture.md) if the files differ but the behavior is shared.

## Recover and retire worktrees

| Status | Action |
|---|---|
| `pending` | Neither branch nor destination is occupied. Inspect the plan before creating. |
| `ready` | The registered branch is clean at the starting commit. The requested files are available. |
| `changed` | Inspect local edits, new commits, missing files or a moved base. Preserve the work. |
| `conflict` | Check for overlapping declarations, a changed task, a missing record, an occupied branch, a detached or locked worktree, or an unexpected path or link. Agree on ownership before proceeding. |

Run `git worktree list --porcelain` and the status command after an interruption. Creation stops on a conflict. If only ready and pending rows remain and the approved inputs are unchanged, repeat the same create command. The helper never force-resets branches or removes partially created worktrees.

To reverse the example after review, close the tab and inspect its changes and commits from the original checkout. Check for ignored files you need to preserve, including local configuration. Back up any needed work and confirm the branch is integrated before removing it.

```sh
git -C ../engineering-factory.worktrees/csv-export status --short --ignored
git log --oneline main..factory/csv-export
git branch --merged main
```

Only for a clean worktree whose local files can be discarded and whose branch is listed as merged, use the matching path and branch from your report. The following commands are manual and intentionally omit force flags.

```sh
git worktree remove ../engineering-factory.worktrees/csv-export
git branch -d factory/csv-export
```

Git removes the declaration with the linked worktree's metadata. Repeat the inspection for each task. If a check fails or Git refuses removal, stop and preserve the branch for its owner. Keep the private report out of version control because it contains local paths and task descriptions.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
