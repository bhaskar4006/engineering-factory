# One change, three tabs

**Define the outcome → Research + Build → Observe**

**Before opening tabs**, finish this sentence in the issue or chat. “A user can ___, ___ still works, and we’ll check it by ___.”

For example, “Show Guest for a blank name, preserve saved names exactly, and try both cases after release.” If changing the stored name is still an open question, resolve it first. A clear, reversible fix can go straight to the test.

**While you work**, use the three tabs below. Research can run alongside a build when the tasks are independent. If the answer could change the design, get it before coding.

| Tab | What to do | When to stop |
|---|---|---|
| **Build** | Fix the greeting so a blank name shows “Guest”. Keep every other name unchanged. | Run the local test. Save the result and the diff. |
| **Research** | While the build runs, use a separate folder. Read the requirements. Find one input a tempting fix might break. | Bring back a counterexample, such as a name with spaces around it. No code edits. |
| **Observe** | Follow an earlier release on the [delivery board](pipeline.md). Pin its push and check the target environment. | If the release needs attention, park the new work and help the owner. Take a fresh reading before expanding. |

Bring the research result into the build tab. Add the test, inspect the complete change and try the user’s action after release. If two tasks need to change the same file or depend on the same decision, do them in order.

### Keep a change in view

In the Observe tab, [start a read-only watch](pipeline.md#watch-one-real-change) for the pull request and target environment. Open the selected push in its own tab. A newer push gets a separate history. Check which revision actually reached the environment after merge. Record the next check, the owner and the time of the last observation.

The watch ends after the requested cycles or when stopped. The monitor skill explains one saved report. For customer impact, [compare release measurements separately](canary.md). If a test or deployment record is missing, leave the decision open.

## Try the layout

In a trusted Factory clone with local `main`, run these commands from the root. The preview requires Python 3.11+ and a recent Git on Linux or macOS. Herdr is optional.

```sh
trial=$(mktemp -d)
python3 worktrees.py plan examples/multitask.json --repo . > "$trial/plan.json"
python3 herdr.py preview "$trial/plan.json"
```

Look for **Build greeting-fix** and **Inspect greeting-research**. The preview opens nothing. Herdr shows five tabs. Use the two named above and **Observe** for this exercise. The extra **Research** and **Review** tabs point to the original checkout. A Git worktree is a separate folder for a branch. The [example plan](../examples/multitask.json) declares one writer and one reader. These declarations help detect conflicts. They cannot enforce file permissions.

<details>
<summary>Create the two local worktrees after checking the plan</summary>

Read `"$trial/plan.json"`. Review the starting commit and paths. Replace `REVIEWED_SHA256` below with that file's `approval` value. The separate tab approval from the preview is for Herdr.

```sh
python3 worktrees.py create examples/multitask.json --repo . --approve 'REVIEWED_SHA256'
python3 worktrees.py status examples/multitask.json --repo . > "$trial/status.json"
python3 herdr.py preview "$trial/status.json"
```

When both show **ready**, use the printed `cd` commands in separate terminals or [open Herdr](herdr.md). Follow [the local test](day-one.md#practice-the-local-test-in-five-minutes) in a scratch copy or use its examples in the build worktree. In the research worktree, try this optional chat prompt after checking both files. Use `$factory-research` in Codex.

```text
/factory-research files examples/greeter/README.md examples/greeter/tests/test_greeter.py -- Which saved name would a naive fix change?
```

Use [the cleanup guide](worktrees.md#recover-and-retire-worktrees) when finished. Preserve any work you want to keep.

</details>

## Know when to stop

For a small fix, agree on the test first. [Try another patch](agent.md) only if a failure taught you something. Stop when the goal is met, the idea repeats or the budget runs out.

For a broader search, put a limit on time, cost and distinct options. Try `python3 iterate.py explore --budget 10` or give [the research skill](portable.md#plan-an-experiment) the same budget. The [37% rule](iterations.md) calls for at least **four measured alternatives** before you focus. A retry adds no new option. Use the [optional worksheet](iterations.md#record-your-own-results) to compare measured options and check one on fresh inputs. If you run out of time before the minimum, report what is still unknown.

## Make the next change easier

Once a month, choose one delay the team shares. Leave a repeatable test, a short example or a build improvement. Check whether someone else can use it without coaching.

If a faster check saves six minutes on 20 occasions in a week, that’s two hours of waiting avoided. Count only time people were actually blocked. Subtract setup, review, fixes and upkeep before claiming a benefit.

[The pattern without tools](pattern.md) · [Team workflow](tools.md) · [Back to the start](../README.md)
