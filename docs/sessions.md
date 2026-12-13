# One goal per project session

A **session** is one conversation in a project folder. A **worktree** is a separate working folder and branch backed by the same Git repository. One session can coordinate several investigations.

## Try the first project

Choose a trusted checkout. [Install the coordinator](day-one.md) for your client or [practice on disposable projects](parallel-work.md). In Codex, send this message.

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

Use `/factory-goal` in Claude Code or regular Kiro. The coordinator can send one read-only agent to trace where the total changes and another to find a counterexample. A single writer checks their findings and can edit on an implementation request. If delegation is unavailable, expect a clear explanation of what ran in the main conversation.

## Open another project while the first runs

Leave checkout open. Start a second conversation in a separate project with the skill installed. In Claude Code or regular Kiro, try

```text
/factory-goal Investigate whether a failed delivery could be lost on retry. Propose a test. No edits.
```

Return to the first project for its diff and test results. The second should have findings and no application changes. Keep both sessions active. Either can pause for a decision or permission. You manage one conversation per goal. There is no need to manage a terminal for every subagent.

## Two tasks in the same repository

Use the [scoped worktree workflow](worktrees.md) for this case. Decide the file boundaries before opening the sessions.

Try the [two-task example](../examples/multitask.json) in a trusted Factory clone with a local `main` branch.

```sh
python3 -IB worktrees.py plan examples/multitask.json --repo .
```

Read the two task descriptions and the proposed folders. One task owns the edit. The other investigates read-only. Both can read the same requirements. If the plan is correct, use the printed `approval` value with `worktrees.py create` as shown in the [creation steps](worktrees.md#2-create-the-local-branches-and-files). Open each printed path in its own assistant session and include the task's file limits in the goal. These are coordination agreements. Check each diff before combining the work.

If the tasks depend on the same unresolved decision, agree on it first. When someone works in another clone, [compare their plan](worktrees.md#compare-plans-across-clones) and check the remote branch again before merging.

## What to check when you return

- **Checkout** should show a specific failing case, a small change and a passing test. If two requests can run together, [step through the competing updates](contracts.md).
- **Delivery** should identify a failure case and a way to check it. The prompt requested research only.
- **After a push** [follow the revision](pipeline.md) while its watch runs. The coding conversation alone cannot verify deployment.

The [launcher preview](https://github.com/bhaskar4006/engineering-factory/pull/1) adds a single command to create a worktree, install the coordinator and start a client. The regular setup above works without the preview.

[All workflows](tools.md) · [Pattern without skills](pattern.md) · [Client instructions](day-one.md)
