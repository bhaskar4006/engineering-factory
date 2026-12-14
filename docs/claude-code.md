# Use Claude Code

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

A network retry should leave the customer with the same receipt. Give Claude Code that goal first and let it trace how the application handles a second request.

For the example, start `claude` in the disposable [Checkout practice folder](parallel-work.md). In [your own project](day-one.md), replace the example with your goal. Use your existing Claude Code login. Normal model usage and data policies apply.

Type `/` in Claude Code chat. Select the command and add your goal.

```text
/factory-goal Fix checkout so a retry applies a coupon only once. Keep other coupons working. Add and run local tests.
```

The goal command runs in the main conversation. When available it dispatches two read-only Explore subagents through the Agent tool. One traces the code and the other looks for failure cases. The coordinator combines their findings. Only a request to implement allows local edits and checks. [Open a separate project session](parallel-work.md) for another goal.

## Standalone research

This option uses the three [planning skills](portable.md) or the full Factory checkout.

For a larger comparison, add `Budget 10 options. Stop after 3 misses.` to `/factory-goal` or `/factory-research`. [See what counts as a miss](portable.md#plan-an-experiment).

```text
/factory-research Our order worker retries successful messages too. What test would catch a lost order?
```

Expect a comparison, a case to preserve and a stop rule. In the Factory checkout, inspect the [two example files](../examples/java-sqs/README.md) before trying

```text
/factory-research files examples/java-sqs/RetryLab.java examples/java-sqs/template.yaml -- Which retry loses B?
```

Check the requested reads. Look for the connection between the response and event mapping. Run the Java example yourself to verify it.

## Choose one task

| In any project with the three skills | What you get |
|---|---|
| `/factory-grill Should a duplicated order ever be saved twice?` | A question for the owner |
| `/factory-research How can we detect missing orders?` | A comparison with a test |
| `/factory-design Retry failed messages and preserve successful orders.` | A draft to review |

Each standalone planning invocation starts in a fresh context with the supplied text and applicable project instructions. Include the decisions you want carried forward. Review [input limits](portable.md) before using sensitive projects.

For a small change in your project's language, [add `--with-build`](project-build.md) and use `/factory-build files PATH -- GOAL`. The installed specialist requests only Read. Review the suggested edit and test in chat. You apply and test the change.

Inside the Factory checkout, the same command shares a worker with the Python exercise. That worker also has Write for the exercise. Decline any write request for `files`. Use the separately installed specialist when you want only Read available.

The following examples require [prepared Factory inputs](cli-lab.md).

| In Engineering Factory | Scope |
|---|---|
| `/factory-map reports/ticket` | One approved package summary |
| `/factory-build demo hello-01` | One new Python candidate in a reserved folder |
| `/factory-review runs/hello-01/evidence` | Optional critique in a fresh, independent session |
| `/factory-monitor reports/tour` | Explain the saved delivery snapshot once |
| `/factory-monitor reports/tour/health.json` | Read the [service receipt](canary.md#let-factory-monitor-explain-the-window) for one interval in a separate request |

Only a person can request `/factory-review`. It cannot approve code. In [risk routing](review.md), `AUTHOR_ELIGIBLE` leaves the decision to a human under policy, `PEER_REVIEW` needs an independent person and `BLOCK` means investigate.

Manual retrospective. [Choose one issue](retrospective.md) monthly, or weekly in a short trial. Nothing runs on save or commit.

## Verify discovery and limits

Check `/skills` and `/agents`. Confirm the hidden `.claude` folder exists and reopen the project. The skills disable automatic model invocation. The goal coordinator uses the main session's permissions. Among the standalone Factory specialists, only the candidate writer has Write. The requirements and design instructions use no tools. A named specialist may also be available outside a slash command. Use an approved workspace and normal permissions.

```sh
claude plugin validate .claude/skills --strict
claude plugin validate .claude/agents --strict
```

[Validation details](validation.md#portable-skills) · [Official skills guide](https://code.claude.com/docs/en/skills) · [Optional API-backed transport](claude-transport.md)
