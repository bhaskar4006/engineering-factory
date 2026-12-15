# Second question, recorded before simulating noisy scores

The [first replay](protocol.md) warrants a pilot by its declared rule, yet
two sparse histories drive most of the result. Preserve that decision and
the original population intact. As a separate stress test, apply the same
frozen rule to the Google test history. Report the comparison even if it
loses. Do not select another ordering from these outcomes.

For a broader process change, test what happens when an agent can search
among 40 ideas with noisy scores. Measure how often it advances a change
that fails a practical target. The 37% checkpoint controls exploration.
This experiment asks a different question about confirmation.

## Fixed design

Use 10,000 simulated searches per scenario. Each has 40 distinct candidates,
one noisy estimate per candidate, and the same 16 independent fresh paired
comparisons for the candidate with the highest estimate. Positive values
are percent gain over the baseline. Require a gain strictly above 3%.
Use symmetric Gaussian noise with standard deviation 4 percentage points.
Evaluate all neutral, all exactly on target, all at 6%, and a mixed pool
with four at 6% and 36 neutral. Also run a symmetric heavy-tailed mixture
and an intentionally invalid correlated batch to test the assumptions.

Compare accepting the highest search estimate, one fresh observation,
the fresh batch mean, repeatedly checking an unadjusted one-sided 5% sign
test from pair 5 onward, and a sign test at the fixed end. Score every
method on the same generated observations. Report false advancement at
the boundary, advancement when a real gain exists and selection failures
in the mixed pool. Report uncertainty from finite simulation. Methods
that use fewer scores are diagnostic controls.

Choose the most sensitive rule on the 6% case among those with at most
5% false advancement in both the neutral and boundary cases in both
independent noise models. Use fewer decisions as tie-break. If none
qualifies, keep the existing advice. Never interpret simulated rates as
production performance. Invalid correlated batches are a warning, not
a tuning set. No automated release, approval or repeated peeking.
