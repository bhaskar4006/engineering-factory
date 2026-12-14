# Use the pattern with your own tools

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

![What if AI tested its own ideas? Several paths branch off. One loops back for another test and reaches a check mark.](images/simple-workflow.png)

Define the goal → Research and build → Observe

Try this in your next issue. You can work with a colleague, an AI assistant or both. For a small change, the issue and its test can carry the whole decision.

## 1. Get the decision right

Ask the smallest question that would change the design. If a shopper taps twice, is the second tap a retry? Decide that first. Then write something a customer, designer and engineer could all check.

> **Goal** · A valid $5 coupon takes a $30 order to $25, including after a retry.
>
> **Protect** · Another valid coupon still works. A retry never creates a second credit.
>
> **Decision** · Check and claim the coupon in one write. Disabling the button misses network retries.
>
> **Evidence** · Reproduce the old failure, exercise simultaneous requests and verify the receipt on the deployed version.

Record who owns the decision. Keep a durable record for changes to money, data, shared contracts or expensive-to-reverse designs. Link the source of truth from the issue. A short note should answer what changed, why, what alternative lost and how to reverse it. Preserve approvals your team needs.

## 2. Do independent work in parallel

Give two investigators the same goal. Ask one to trace the behavior and compare approaches. Ask the other for the smallest counterexample and a test. Each should report one finding, its evidence and an uncertainty before seeing the other’s answer.

Combine their findings before a single writer changes the code. Working alone? Label both passes as your own. A test can expose a mistake that both investigators share.

Send each investigator the decision and relevant files. Keep unrelated logs, personal data, secrets and final evaluation cases out. Measure total input and output tokens, including repeats, if you want to check savings.

For a second project, leave the first session open and start another. For two jobs in one repository, separate branches and working folders help. Agree on [file ownership](sessions.md#two-tasks-in-the-same-repository) and shared interfaces first. A shared database, port or unsettled design can still force an order.

## 3. Match the effort to the question

| Situation | Practical move | Evidence to keep |
|---|---|---|
| Clear, reversible fix | Run an example that should fail. Make the smallest edit. Rerun the focused and wider tests. | Which cases failed before and passed after, including one preserved behavior. |
| Several credible designs | Choose a baseline, metric, constraints and budget. Let AI propose alternatives. Measure them using the same evaluator. | Distinct trials, reasons for rejection and one evaluation on fresh cases. |
| Critical rule | Keep a reviewed rule and a success case outside the proposal. Check the model and the implementation independently. | Assumptions, counterexamples, limits of the result and the release revision. |

For a deliberate full search over cheap options, commit to a budget such as 32 or 37 **distinct** trials. Explore broadly for `ceil(0.37 × budget)`, then try improvements to the strongest options. If cost or safety stops a full search early, record it as incomplete. Count retries separately. [Compare the exact cutoff and the software budget](math.md#when-to-stop-looking).

**Check the measurement.** Compare old and new results on the same inputs. A median can improve while one customer is worse off. Set a limit on slowdowns before testing. [Try all three examples](math.md#why-a-better-median-can-lose).

## 4. Review through several lenses

| Lens | Question | Useful evidence |
|---|---|---|
| Customer and design | Can a simpler change preserve the same promise? | Example, affected callers and rejected alternative |
| Correctness | Did a new pass hide a new failure? | Named before-and-after results and a fresh test |
| Performance | How do time and memory grow? How slow are the slowest requests? | Time and space complexity, workload, median and p95 latency |
| Concurrency and failure | What if two requests overlap, an update times out or a retry arrives late? | Reproduction, fault handling, recovery and rollback |
| Impact | Who could be hurt? Can the change be reversed safely? | Owner, scope, risk and evidence of the deployed version |

Use a risk estimate to prioritize attention. Never let a score cancel a failed check or required review. Ask a peer about critical or unknown effects. A human author decision may be enough for a bounded low-risk edit under existing policy. The [included screen](review.md) handles a narrow Python case. Use your project’s checks for other stacks.

## 5. Observe the result

Match the reviewed code to the deployed revision. Try the original customer action. If the receipt is wrong, pause and use the agreed recovery plan. If you cannot connect the release to the observation, record the gap.

Once a month, look for one recurring delay. Compare the median time waiting for review, changes sent back, regressions after release and total cost per verified change. Count failed attempts in the cost. If ten verified changes cost $120 including retries, that is $12 per change. Track the work as a team. Try one improvement and check whether it helped.

[First lesson](tutorial.md) · [Math and statistics](math.md) · [Try the example](../README.md#try-it-in-two-minutes) · [Review by risk](review.md) · [Follow delivery](pipeline.md) · [Optional skills](day-one.md)
