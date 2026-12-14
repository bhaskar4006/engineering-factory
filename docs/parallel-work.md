# One goal per project session

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

Start one conversation in each project folder and give it a goal. In one, a developer can investigate a retry. In the other, they can try a separate improvement without losing the first investigation.

There are two ways the work can proceed in parallel.

- Inside one project, the coordinator can ask a researcher to compare ideas while a tester looks for a counterexample. They report back to the same conversation. Keep one writer responsible for the change.
- Across projects, start a second session in its own folder or [worktree](worktrees.md). The first can keep working while you describe the next goal.

<p align="center">
  <a href="tutorial.md#open-the-instructions"><img src="images/eight-skills.png" width="440" alt="One goal. Eight skills. A coordinator asks a researcher to find alternatives and a tester to find counterexamples. One editor tests the change. Choose Goal, Grill, Map, Research, Design, Build, Review or Monitor as needed."></a>
</p>

Use the [eight skills](tutorial.md#open-the-instructions) as needed. You can start with the coordinator alone. If your assistant cannot delegate, ask it to report which checks it performed itself.

## Try it with two projects

From a trusted Factory checkout, choose your client. Replace `codex` with `claude` or `kiro` as needed.

```sh
python3 -B practice.py --client codex
```

The command prepares two new temporary folders and prints one prompt per project. It copies only the practice files and the coordinator skill. No assistant, model call or test runs during setup. Open each folder as its own project. Review and trust these example files before granting the client access. Normal model usage and permissions apply.

### Session A · Checkout

Open the printed `checkout` folder in the selected client. With Node.js 20 or later available, paste this in Codex chat. Use `/factory-goal` for Claude Code or regular Kiro.

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

One read-only agent looks at how the total changes. Another identifies a test that could expose the bug. The coordinator should reproduce the failure, make the edit and run `node coupon.test.mjs`. Look for a $30 cart that stays at $25 after a $5 coupon and a retry. A different coupon should still work.

This [small example](../examples/sessions/checkout/README.md) passes the updated cart into the retry. For simultaneous requests, [step through two competing updates](contracts.md), then test your own database.

### Session B · Orders

Leave Checkout running. Open the separate `orders` folder in a new session. Send the second prompt.

```text
$factory-goal Investigate whether retrying only failed orders can lose an order. Explain the risk and propose a test. No edits.
```

The coordinator should report the interaction between `RetryLab.java` and `template.yaml`. One agent checks how the handler reports failed messages. The other looks for a case where the queue ignores that response. Expect a recommendation and a test idea. No files should change. [Check the Java simulation separately](../examples/java-sqs/README.md).

## What to look for when you return

You can use the same [short decision format](pattern.md) in both sessions. Save one line about the expected result, one line about the evidence and one line about the next choice. A second agent or an extra terminal is useful only when it can answer a different question.

| Session | Expected handoff | Check before moving on |
|---|---|---|
| Checkout | A small edit, new test and actual results | Did the test fail before the fix and pass after? |
| Orders | A finding and its supporting evidence | Is the queue setting verified in the target environment? |

Look for the actual workers used and any gaps. Some hosts perform the assignments sequentially or in the main session. Leave each session open while it works. Your client may pause for input or permission. Closing the client can stop work.

## Apply this to real projects

[Create a worktree and launch one session](sessions.md) per project. To keep your current folders, [install just the coordinator](day-one.md). Keep deployment credentials, private records and withheld tests outside the workspace the assistant can see. Keep a single writer per change.

- Different projects. Use separate folders and sessions. Leave a short note in each session with the outcome, evidence and next decision.
- Same repository. For independent changes, use [Git worktrees](worktrees.md) to isolate branches. If two changes need the same files or a shared decision, [order the work](release.md). [Herdr](herdr.md) can open a reviewed terminal layout if useful.
- After a push. Start a [read-only delivery watch](pipeline.md#watch-one-real-change) when needed. Each observed push has a separate history. Check the deployed revision and [customer outcome](canary.md). The watch stops at its limit or when its process stops. A saved report is one observation.

[All workflows](tools.md) · [Use the pattern without skills](pattern.md) · [Back to the start](../README.md)
