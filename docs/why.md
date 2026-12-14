# What this factory adds

**Follow the evidence from the first question to the released change.** Use [the pattern](pattern.md) even if you skip every skill. You can keep your existing coding tool, build process and review rules.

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

- **A better test mattered more than a different runner.** Both verification paths missed the same plausible mistakes, then rejected all eight planted defects with the improved check.
- **A faster schedule can lose on new data.** A promising change from the [40-trial experiment](iterations.md) made results worse under another workload. We kept the default.
- **Parallelism costs resources.** [52 paired runs](../benchmarks/verification/README.md) on an earlier test suite saved about 40% elapsed time with about 11% more CPU. Measure the effect on your own queue and bill.

Start with a reversible change. Ask a peer for a convincing wrong answer, then see if your test catches it. Measure review and repair time alongside elapsed time and escaped failures. Drop optional steps that consistently change no decision.

[Research and acknowledgments](appendix.md) · [Evidence and limits](validation.md) · [Developer guide](day-one.md)

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
