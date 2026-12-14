# Prepare a peer review from two commits

A reviewer opens a patch and recognizes the function. The harder part is remembering which services rely on its old behavior. Two commits and a map of callers can turn that uncertainty into a focused review.

From a trusted Factory checkout, this optional command reads local Git history and asks up to three questions. It works with any language. Your usual review, tests and release process stay in place.

## Start with Git alone

Use Python 3.11+ on Linux or macOS and local Git supporting `--no-lazy-fetch`. Start from the trusted factory directory. Set `CHECKOUT` to the project being reviewed. On a fresh branch record the reviewed starting revision before making the change. For an existing branch use its agreed full base SHA.

```sh
CHECKOUT=/path/to/project
BASE_SHA=$(git --no-lazy-fetch --no-replace-objects -C "$CHECKOUT" rev-parse --verify HEAD)
```

After testing and committing in the project, inspect the whole branch with the saved base.

```sh
python3 -B tools/change.py --repo "$CHECKOUT" --base "$BASE_SHA"
```

Use `--head "$HEAD_SHA"` to pin a specific tip. Use full 40-digit SHA-1 commit IDs. Only the literal `HEAD` can stand in for the tip. The command resolves it locally and checks that it stayed put. Detached HEAD and linked worktrees work too. The output excludes staged, unstaged and untracked files.

For a last-commit-only comparison, use the first parent of the latest commit (`HEAD^1`) as the base. A two-commit change might modify a Go service and fixture first, then a TypeScript test. Comparing only the last commit would show one path and miss the other two.

Check the two printed commits against the intended change. A valid ancestor may be old. If the target advanced independently, using its latest tip as the base could misreport target-only changes as deletions. The command stops on divergence or missing ancestry. Compare from a verified common ancestor for historical review, then check integration with the current target separately. Repeat after a rebase, squash, new head or change of target.

Add `--details` to see escaped paths, old and new Git modes and, with a catalog, package IDs, owners and caller repositories. Moves appear as a deletion and an addition so both paths receive attention. Symlinks and submodule pointers are reported without following their targets. Path-based hints about access, deployment, agent instructions, dependencies and data need human interpretation. Read the full diff and review affected callers even when no hint appears.

## Check caller impact

Supply the actual repository name and a [reviewed catalog](catalog.md) with its revision pinned to the comparison base. The tool trusts the identity you supply. It never reads a remote URL.

```sh
python3 -B tools/change.py --repo "$CHECKOUT" --base "$BASE_SHA" \
  --name example/shop --catalog /private/catalog.json --details
```

1. Check each changed path against the most specific package root and any explicitly referenced contract or test. Hidden or unsupported paths can remain unmapped. A stale repository pin suppresses the lookup.
2. Ask the owners of direct callers (distance 1) for a compatibility test. Check the downstream journey for more distant callers. The list shows each other package once at its shortest distance. A touched package directly calling another touched package is marked separately. Review dependency cycles together.
3. Confirm new, external and missing consumers yourself. Even complete path mapping only describes the supplied graph. A base catalog can miss a client introduced in the change.

If you already used the [shared behavior specification](spec.md), append `--decision /private/review/decision.json` to that command. The tool preserves open questions and compares the decision's package fingerprint against the current graph. It requires one mapped package covering all changes. New callers, a different affected revision or unmapped paths invalidate the match. An unrelated catalog edit can leave it intact. A `handoff_scope` result matches the scope of a [human-led change in any language](spec.md#a-human-handoff-in-any-language). A match connects planning scope only. It cannot authenticate a reviewer, check implementation behavior or replace [verification](review.md). Synthetic decisions are rejected.

## Optional private handoff

When a peer needs to repeat the comparison later, add `--name OWNER/REPO --receipt /private/new-record.json` to the Git-only command, or add just `--receipt` to the catalog command. Choose a fresh file in an existing private directory outside version control. The command also checks for linked worktrees of the project, including peer branches and detached checkouts. The tool requests mode 0600 and refuses existing files, the reviewed checkout, its Git directories and the factory. Nothing is written by default.

The JSON record contains the version, kind, UTC observation time, repository name, exact commit pair, path and known caller counts, mapping coverage and decision link status. Unknown counts are null. It omits source, paths, package or owner names, questions and test results. Repository and commit IDs can still be sensitive. Keep the record private. Recheck the pair and rerun with the same reviewed inputs before relying on the counts. No automatic upload, integration or approval occurs.

## Exercise both paths offline

```sh
python3 -B -m unittest -v tests.test_change
```

The [synthetic exercises](../tests/test_change.py) compare Go source and a module file without a catalog, then follow a TypeScript library change to two direct callers and one shared downstream app. They create disposable repositories and never run their contents.

Exit 0 means the report was produced, including any warnings. Exit 2 means invalid input or an incomplete operation. An empty comparison has no questions and cannot produce a receipt. Git reads have a 15-second timeout each. The raw path list is limited to 2 MiB and 2,000 entries. Split larger changes for review. The command never fetches, checks out branches, installs dependencies, invokes a model, runs project hooks or evaluates tests.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
