# Find failures earlier in serial CI

A developer waits for a long test to finish, only to learn that a quick check could have exposed the mistake at the start. Replay three orderings against complete build logs to see how quickly each would return a useful failure.

This local command uses the Python standard library and no network. It prints a proposed order once and leaves CI unchanged.

```bash
python3 tools/lab.py demo
python3 tools/lab.py order examples/lab/checks.csv --json
python3 -m unittest tests.test_lab
```

The bundled [CSV](../examples/lab/checks.csv) is synthetic. Among eleven failed builds in the final window, moving contract checks first cuts the average modeled time to first failure from 72.45 to 11.36 seconds. Green builds take the same total time. Treat this as an example of interpreting the output.

## Run a local experiment

For a different question, [compare a single finalist on fresh workloads](confirmation.md). That tool measures the consistency of a gain. This page uses a separate, stricter decision rule for serial CI. [See why testing more candidate orders left the default unchanged](../benchmarks/evolution/README.md#what-happened-on-public-ci-histories).

```bash
mkdir -p reports
python3 tools/lab.py measure > reports/archive-checks.csv
python3 tools/lab.py order reports/archive-checks.csv
python3 tools/lab.py order reports/archive-checks.csv --json > reports/order.json
```

`measure` creates 60 ZIP release fixtures in memory and times three real checks against each. Every second fixture has an incorrect release tag, every fifth has a bad schema, and every seventeenth has a truncated payload. All 180 checks run. Durations vary with CPU load. The injected fault frequencies make this a test of the method.

For a useful decision, export your independent serial checks in [this format](../examples/lab/checks.csv). One row records one completed check. Keep the same checks in baseline order for every build, including failed builds. Use increasing integer build IDs, simple check labels, positive elapsed seconds and `pass` or `fail`. Define a representative time window in advance. Use complete traces, including green builds. A fail-fast pipeline needs a temporary observation window that continues through every check. Never infer an unrun result.

The experiment has a fixed budget of three orderings.

1. Train on the earliest 60% of builds, rounded down. Compare the current order, shortest mean duration first and highest smoothed failure frequency per second first. The latter ranks by `(failures + 1) / mean_seconds` because every check has the same observation count.
2. Pick the order with the lowest summed time to first failure on failed builds in training. Retain the current order on a tie. Freeze the choice.
3. Replay the chosen order on the latest 40% exactly once. Record the paired reduction, mean and p90 time to first failure. At least ten failed builds must appear in each partition. A worse or unchanged mean blocks a recommendation.

The model changes the order only. Green builds take the same total time under replay. It assumes runtimes and outcomes are independent of order. Parallel jobs, caches, setup dependencies, state reuse, flakes, authorization gates and ordered release checks can break that assumption. Keep those outside this experiment. Never reorder a required sequence such as first reproducing a defect, then verifying a fix. If the result merits discussion, try the order in a separate local lane, run every required gate and measure the actual impact on a new window. Repeatedly tuning against the same holdout overstates the evidence.

## Interpret the decision

Does a reduction from 15 to 12 milliseconds qualify? It meets the 20% cutoff exactly. Durations accept up to 18 decimal places. Replay uses exact fractions to compare candidate orderings and the guardrails. It converts results to ordinary numbers for display.

| Result | Developer action |
| --- | --- |
| STOP | The p90 time to first failure grew by more than 10%. Investigate slow cases before any change. |
| HOLD | Collect more complete traces with at least ten failed builds in each window. |
| KEEP | Retain the current order. The proposed change misses the practical threshold, shows inconsistent improvement or fails to improve the mean. |
| DISCUSS | Review ordering assumptions, then compare against the original sequence in a separate run on fresh builds. |

We checked the threshold using 1,199 synthetic traces. Each trace contained 25 builds with a passing check of `n` milliseconds followed by a failing check of `4n` milliseconds for `n` from 1 to 400. We also tested a passing check one millisecond longer and, where positive, one millisecond shorter. Integer arithmetic predicts 800 discussions and 399 decisions to keep the existing order. The previous floating-point calculation missed 111 cases at the boundary. The exact calculation matched all 1,199. This precision had a cost. A separate 100,000-row input took about one second locally, up from half a second on the same host. Both runs were single observations.

Each failed build contributes `100 × (before − after) / before`. Take the median across builds. This can differ from comparing the two displayed means. A discussion requires at least 20% median improvement and a positive lower endpoint for the displayed interval. The interval uses binomial order statistics for the median, with nominal coverage of at least 95% for independent, identically distributed continuous differences. At ten observations it spans the second to ninth sorted values. Shared failures, build queues and repeated looks can invalidate that interpretation. Inspect the underlying logs and assess practical risk before changing a workflow.

## Keep the evidence

Use UTF-8 CSV under 16 MiB, up to 100,000 rows. Keep real logs and reports in approved access-controlled storage. The repository ignores `reports/`, but a Git ignore rule provides no confidentiality. Exclude secrets, employee names and customer content.

Append `--json` to `demo` or `order` for structured output with the CSV digest. A successful analysis exits 0 even on STOP. Invalid CSV exits 2. Record the data window, input digest, code revision, original order, proposed order, assumptions and actual result from a fresh CI run. Revert if the change slows the long tail or breaks a dependency.

For parallel builds, try the [assignment benchmark](experiments.md) and [40-trial experiment](iterations.md). Each uses an independent evaluation window to challenge its selected proposal.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
