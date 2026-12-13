# One local Git worktree per task

Use two worktrees when a developer can make progress on independent changes. Each worktree has its own branch, working files and index. You can leave unfinished edits in one tab while running a check in the other. Keep each task small enough to review separately. If the queue is backed up, review an existing change first.

**Git worktrees share the object database, refs, repository configuration and usually hooks. They do not provide security isolation.** Use a trusted, fully cloned local repository, a recent Git with `worktree list --porcelain -z`, and Python 3.11 or newer. Check local filters and shell startup behavior before using a repository. Keep untrusted generated code inside the [isolated verifier](runbook.md).

## 1. Review the plan

Run from the harness root. This example targets the harness itself on local branch `main`. You can point `--repo` at a separate trusted checkout and supply a manifest for that project. Use the checkout root.

```sh
mkdir -p reports
python3 worktrees.py plan examples/worktrees.json --repo . > reports/worktrees.json
cat reports/worktrees.json
```

The preview reads Git without creating branches or folders for the tasks. It names the exact starting commit, local branch and destination path for each task. The [example manifest](../examples/worktrees.json) splits a CSV export and a cost regression test. For a checkout named `engineering-factory`, the layout is as follows.

| Task | Local branch | Sibling directory |
|---|---|---|
| Queue export | `factory/csv-export` | `../engineering-factory.worktrees/csv-export` |
| Cost test | `factory/cost-rounding` | `../engineering-factory.worktrees/cost-rounding` |

Review the purpose, file scopes, destination paths and `base_sha`. Check that the local base already has the commits you intend to use. **Uncommitted changes stay in the original checkout.** This tool performs no fetch, pull, push, model invocation or scheduling. Its Git commands disable hooks and Git transport protocols. A normal command in your new tab can use the repository's configured hooks and other integrations.

## 2. Create the local branches and files

Replace the placeholder with the reviewed `approval` from the plan. The fingerprint covers the absolute checkout, base branch, pinned commit, ordered tasks, purpose, paths and branch names. It records what you inspected. It cannot establish who approved the work.

```sh
python3 worktrees.py create examples/worktrees.json --repo . --approve 'REVIEWED_SHA256'
python3 worktrees.py status examples/worktrees.json --repo . > reports/worktrees.json
cat reports/worktrees.json
```

Each branch starts at the same immutable commit. The command creates new branches without force or upstream tracking. An identical ready worktree is reused. If the base or plan changed, inspect a fresh plan before proceeding. A status report is a snapshot. Recheck before relying on it.

## 3. Use one tab per task

For managed tabs, follow the [Herdr guide](herdr.md). Preview first. Opening tabs requires its own reviewed digest and all worktrees must be ready.

```sh
python3 herdr.py preview reports/worktrees.json
python3 herdr.py open reports/worktrees.json --approve 'REVIEWED_TAB_SHA256'
```

You can also open the two absolute `path` values in separate terminals. Confirm `git status --short --branch` in each. Tell the developer or interactive assistant the task purpose, declared files, counterexample and stop condition. Keep service ports, test databases and temporary outputs separate across tabs. Before review, compare each branch with the plan's starting commit, inspect out-of-scope edits and verify the combined behavior after integration.

[Parallel builds](parallel.md) run independently approved remote-issue snapshots through the harness. Opening local worktrees alone starts no builds.

## Plan your own work

Copy the example to `worktrees.local.json`. Supply a local branch name as `base` and one to twelve tasks. Use unique lowercase IDs of up to 40 characters, beginning with a letter and containing letters, digits or single hyphens. Keep `purpose` to one printable line of at most 240 characters.

- `reads` contains existing, read-only context. Multiple tasks may read the same file. For a research-only task, use an empty `writes` list.
- `writes` contains existing files or intended new files. Use exact repository-relative paths, up to 40 per list. Exclude globs, hidden paths, symlinks and submodule boundaries. Keep each file in only one list per task.
- The planner blocks two writers, a writer overlapping another task's input, and parent-versus-file conflicts. It folds case when comparing declarations. It cannot infer a shared service or interface, and these declarations do not restrict filesystem access. Sequence dependent changes separately.

## Recover and retire worktrees

| Status | Action |
|---|---|
| `pending` | Neither branch nor destination is occupied. Inspect the plan before creating. |
| `ready` | The registered branch is clean at the starting commit. The requested files are available. |
| `changed` | Inspect local edits, new commits, missing files or a moved base. Preserve the work. |
| `conflict` | Inspect existing branches, detached or locked worktrees, unexpected paths and links. Choose a new task ID when ownership is unclear. |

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

Repeat the inspection for each task. If a check fails or Git refuses removal, stop and preserve the branch for its owner. Keep the private report out of version control because it contains local paths and task descriptions.
