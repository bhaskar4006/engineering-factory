# What this factory adds

An idea is easier to explore when you know what would count as progress. Begin with [`factory-goal`](tutorial.md#2-give-the-coordinator-one-goal). Describe the outcome you want and the promises the software must keep. Leave the solution open.

AI can then explore different approaches, test the assumptions behind them and learn from what fails. The same goal guides the first experiment and the check after deployment. You can [adopt the pattern](pattern.md) with the tools you already have.

## What the evidence changes

| Easy mistake | How to spot it here |
|---|---|
| Trusting a test count | [Compare test names](junit.md). A fix for blank names can break names with spaces while the score stays flat. |
| Settling on the first promising idea | [Budget the search](iterations.md). With ten trials, explore at least four distinct alternatives before narrowing. Retest the best on fresh data. |
| Optimizing away a customer order | [Compare a retry](../examples/java-sqs/README.md). Four attempts preserve all three orders. Three attempts lose one. |
| Missing a caller | [Trace a branch](change.md) through its direct and indirect consumers. When a revision is out of date, recheck the affected paths. |
| Parallelizing conflicting changes | [Compare the planned files](worktrees.md#compare-plans-across-clones) before assigning work. Keep independent research moving. |
| Trusting an earlier review | [Follow the release revision](pipeline.md) separately from the original push. A successful staging run leaves production unconfirmed. |
| Celebrating a slow release | [Check the customer journey](canary.md). In the demo a successful deployment exceeds the latency limit. |

## What changed our minds

- A better test mattered more than a different runner. Both verification paths missed the same plausible mistakes, then rejected all eight planted defects with the improved check.
- Saving earlier ideas changes the stopping decision. In [2,000 fresh simulations](README.md#what-the-experiment-found), a smaller budget and a shorter wait saved trials but missed some improvements. Early stopping stays optional.
- A faster schedule can lose on new data. A promising change from the [40-trial experiment](iterations.md) made results worse under another workload. We kept the default.
- Parallelism costs resources. [52 paired runs](../benchmarks/verification/README.md) on an earlier test suite saved about 40% elapsed time with about 11% more CPU. Measure the effect on your own queue and bill.

Start with a reversible change. Ask a peer for a convincing wrong answer, then see if your test catches it. Measure review and repair time alongside elapsed time and escaped failures. Drop optional steps that consistently change no decision.

## The 2027 vision

The ambition is to give people more time for discovery. A person describes who needs help, the result that matters, the limits on cost and risk, and the conditions that require a pause. Within those boundaries, AI explores designs, writes and tests the code, deploys through an approved pipeline, then follows the exact release into service. The outcome informs the next design.

Today, people still decide what ships. A [bounded watch](pipeline.md#watch-one-real-change) collects deployment evidence. The [service check](canary.md) compares a measured window with limits set in advance. [`factory-monitor`](tutorial.md#monitor) explains one saved file at a time. A result that needs judgment goes back to a person.

A team can start now by measuring the time from an idea to a verified outcome. Include time waiting for design decisions, review, rework and recovery. When writing code gets faster but customers still wait just as long, that record tells you where to look next.

[Research and acknowledgments](appendix.md) · [Evidence and limits](validation.md) · [Developer guide](day-one.md)

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
