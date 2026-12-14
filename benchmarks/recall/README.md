# When an agent can go back, when should it stop?

[The math](../../docs/math.md#what-changes-when-we-can-go-back) · [How we tuned the rule](#how-we-tuned-the-rule) · [Try your own history](#replay-a-search) · [Reproduce the study](#reproduce-the-study)

Saving an idea is cheap. Finding out whether the next one is better still takes work.

In 175 of 1,000 simulated scheduling searches, no proposal after trial 15 beat the early favorite under the training rules. The Factory could go back to it. **173 of those 175 early favorites passed fresh checks.** The other two failed. That is why the last check matters.

The experiment found no clear reason to move the 37% checkpoint later. With a cap of 40 trials, the Factory already keeps earlier winners. Trial 15 is when it starts favoring refinements. It normally runs all 40. Deciding when to narrow the search and deciding when to finish are separate choices.

## What worked

Every search used 40 training builds and a separate set of 40 validation builds. A method could only choose among the trials it had seen. The table counts trials spent searching. The same final check is separate.

| Rule | Mean trials | Passed out of 1,000 | Mean benefit |
|---|---:|---:|---:|
| Full Factory search | 40.0 | 970 | 6.90% |
| Choose the best at 15 | 15.0 | 974 | 6.92% |
| First new record after 15, with recall | 24.3 | 976 | 6.94% |
| Stop after eight misses, with no minimum | 10.8 | 968 | 6.90% |
| Hybrid, explore 15 then allow eight misses | 26.9 | 975 | 6.95% |
| Same budget as the hybrid, stop times exchanged | 26.9 | 972 | 6.91% |
| Fixed 28 trials, chosen from pilot data | 28.0 | 975 | 6.95% |

Benefit is the mean of each validation window’s median percentage time saving, counting a failed window as zero because the baseline stays. The [complete table](summary.csv) also gives raw gains before that fallback. These are modeled build times. A trial is one distinct scheduling alternative. No GPU-hours, model tokens, dollars or developer hours were measured.

The hybrid used 26,903 trials instead of 40,000, a **32.7% reduction in search trials**. Its mean benefit differed from the full search by +0.049 percentage points. The paired 95% interval ran from −0.012 to +0.112. The data are compatible with a small loss or gain.

Was the timing clever, or did a shorter search simply do well here? We swapped the hybrid stop counts between adjacent searches. Both groups spent exactly 26,903 trials. The difference was +0.030 points, with a 95% interval from −0.006 to +0.070. We found no clear quality advantage from adapting the stop time. This leaves some uncertainty in either direction.

## What to try in practice

- For a routine fix, start with a failing test. Skip the search.
- When a new trial is expensive, [choose a stopping rule](../../docs/iterations.md#try-adaptive-stopping-with-recall) before you start. The first-record option stops on an improvement. Patience stops after a stretch without one. Both remember earlier winners.
- For unknown or costly failure modes, keep a wider search budget and require independent checks. Do not infer convergence from a quiet stretch.
- For a new workload, replay its own history. Choose the stopping rule before looking at fresh validation data. Reserve a final check even if the search stops early.

Both [goal and research skills](../../docs/portable.md#plan-an-experiment) can plan either rule. The local scheduling runner applies the rule only on request. Its default is still the full budget.

## How we tuned the rule

We used the same workflow on the search itself. The question was whether we could spend at least 20% fewer trials than the 40-trial first-record rule. We allowed a drop of at most 2 percentage points in the pass rate and 0.20 points in average benefit. These are limits for this experiment. Set your own before looking at results.

1. Explore. On the original 1,000 cases, try 15 combinations of five budgets and three rules. A cap of ten with two misses led the first round.
2. Refine. Try 25 more settings near the cheapest one that meets the quality criteria. One miss replaced two on trial 16. The [40-setting log](tuning.csv) records each decision. Row zero is the comparison.
3. Freeze. Keep a cap of ten. Explore four options, then stop after one miss if a candidate qualifies. Check this single choice against the original rule on 2,000 new pairs of simulated build histories.

| Fresh comparison | Mean trials | Passed out of 2,000 | Mean benefit |
|---|---:|---:|---:|
| First new record after 15, cap 40 | 23.98 | 1,947 | 6.94% |
| One miss after four, cap 10 | 5.08 | 1,936 | 6.92% |
| Same ten-trial plan, use all ten | 10.00 | 1,933 | 6.86% |
| Same total effort as one miss, exchange stop times | 5.08 | 1,934 | 6.91% |

The short rule used 10,155 trials versus 47,960. It met the study limits with 78.83% fewer search trials and 11 fewer passes. This compares two complete plans. Changing the budget also changes which ideas the search proposes.

Most of the saving came from a shorter plan. In 1,856 of 2,000 searches the short rule stopped at trial five, its first opportunity. Exchanging stop times between neighboring searches kept total effort identical. Adapting the timing added only 0.008 percentage points of average benefit in this comparison.

The biggest risk was a change in the workload. With up to 40% extra timing noise, just 107 short-rule choices and 151 first-record choices passed. With perfect forecasts neither group passed. On [timings from real tests](../../docs/iterations.md#what-happened-with-our-own-tests), no schedule qualified and patience used the full budget. A short wait is a candidate for this simulation. Test it on your own history before adopting it.

<details>
<summary>Selection, uncertainty and reproduction</summary>

The first 15 settings combine caps 6, 10, 16, 24 and 32 with full search, first record and two misses. Each cap sets its own checkpoint, rounded up from 37%. The next 25 come from nearby unused combinations of caps 2–40 and full, record or 1, 2, 3, 4, 6 or 8 misses. [The script](tune.cjs) excludes redundant rules that cannot stop early. It shares a prefix only when the checkpoint and training history match.

During development, keep half of each quality allowance in reserve. Rank eligible settings by mean trials, then higher benefit, then more passes. Keep the earlier choice on exact ties. The nine-trial and ten-trial caps with one miss tied on these cases. The script checks the SHA-256 of the development log before confirmation.

Each fresh pair uses training seed `101500000 + i` and validation seed `102500000 + i`, for i from 0 to 1,999. A choice sees only its training prefix. Failed validation contributes zero benefit. The [confirmation record](confirmation.json) includes the other controls and the SHA-256 of each ordered list of [trials, selected round, pass flag] triples encoded as compact JSON. Running both policies through the Python runner reproduced both fingerprints.

| Short rule relative to first record | Estimate | Paired 95% interval | Required lower bound |
|---|---:|---:|---:|
| Fewer search trials | 78.83% | 78.49% to 79.16% | 20% |
| Pass rate, percentage points | −0.55 | −1.30 to +0.20 | −2.00 |
| Benefit, percentage points | −0.022 | −0.082 to +0.036 | −0.20 |

Each interval uses 10,000 paired percentile bootstrap resamples with seed 104500000. Savings use the ratio of total trials. All three lower endpoints must meet the stated limits. The exchange comparison resamples adjacent pairs together. Its benefit interval was +0.001 to +0.018 points. Other controls are descriptive. The intervals measure uncertainty within this simulator. They cannot estimate agent tokens, cost or production performance.

From the Factory root, use Node.js 20+. The first command is a quick cross-check. The second regenerates all 40 settings and the independent comparison and checks both saved files. To inspect each stage separately, use `--tune` or `--confirm`. These commands read local files and print to the terminal.

```sh
node benchmarks/recall/tune.cjs
node benchmarks/recall/tune.cjs --check
```

</details>

## What a plateau can hide

In the [Factory’s saved example](../../examples/iterations/ci/rounds.csv), the lead changed at trials 4, 15, 16 and 18. Stopping after eight misses from trial 4 would end at 12. Waiting for the first record after 15 ends at 16. The hybrid starts its patience clock after trial 15 and resets it on each improvement. It stops at 26 with trial 18, the same pick as the full search.

A second example comes from [Paras Chopra’s published Claude Code experiment](https://github.com/paraschopra/autoresearch-sample-efficiency-macos/blob/0fdac1013f51070a944e5f5c46dc13a759ecfe2e/results.tsv). After the baseline, 34 attempts optimized validation bits per byte. Lower is better. An early lead at 10 survived nine misses. The next record arrived at 20. The best arrived at 33.

| Rule on that recorded order | Stop | Pick | Validation loss |
|---|---:|---:|---:|
| Eight misses from the start | 18 | 10 | 1.328572 |
| First record after 13 | 20 | 20 | 1.321008 |
| Hybrid with a 13-trial minimum | 34 | 33 | 1.305486 |
| Full recorded search | 34 | 33 | 1.305486 |

This is one retrospective example selected to illustrate a risk. The [author’s findings](https://github.com/paraschopra/autoresearch-sample-efficiency-macos/blob/0fdac1013f51070a944e5f5c46dc13a759ecfe2e/findings.md) describe a fixed 10-million-token training budget per experiment. We replayed recorded results. We did not rerun the agents, change their order or obtain an independent test score for those models.

## Replay a search

From the Factory root, use Node.js 20 or newer. No package install, account or model is needed. The first command uses the saved Factory example. The second reproduces the 34-attempt example using only the trial numbers that set a new record.

```sh
node benchmarks/recall/replay.cjs
node benchmarks/recall/replay.cjs --history 34 1,2,4,5,10,20,21,22,23,25,26,27,33
```

Try several patience values on the same order with `--sweep`. The last column names the first later record you would have missed. In the saved example, waiting one miss stops at 17 and misses 18. Waiting two stops at 20 and keeps 18. That later result is visible only in hindsight.

```sh
node benchmarks/recall/replay.cjs --sweep
node benchmarks/recall/replay.cjs --patience 4 --lock path/to/lock.json
node benchmarks/recall/replay.cjs --sweep --tsv path/to/results.tsv
```

Use a completed Factory lock, or a uniform tab-separated file with `status` and `val_bpb` columns. The first data row is the baseline. A later `keep` with a lower positive loss sets a record. A `discard` or `crash` costs a trial. For another metric, use `--history COUNT ROUNDS` with increasing record numbers starting at 1 or later, or `none`. Exclude the baseline. Pick 0 retains it.

Replay treats the supplied history length as the planned cap. A truncated log cannot tell you what the next idea would have been. Use [Python replay](../../docs/iterations.md#compare-with-the-secretary-problem) to inspect a run that stopped early. Neither tool authenticates the log or reruns tests.

## Why cheap recall changes the question

Imagine 40 ideas in random order. Each has a distinct, fixed quality and you can rank the ideas you have seen. Watch 15 and stop at the next record. If no record arrives, go to the end.

| Final choice | Chance of selecting the best of all 40 | Average ideas seen |
|---|---:|---:|
| Commit on the spot | 37.57% | 30.03 |
| Same stopping time, with an earlier favorite saved | 75.07% | 30.03 |
| Inspect all 40, then choose with free recall | 100% | 40 |

The difference is easy to see. If the best idea was among the first 15, nothing later beats it. That happens in 15 of every 40 random orders on average. Recall rescues every one of those cases. A later record can still make us stop too early.

<details>
<summary>Exact probabilities and the cost of looking again</summary>

For a sample of `r` out of `n`, the [classical success probability](../../docs/math.md#where-does-the-37-rule-come-from) is `p = (r/n) × sum(1/k, k=r…n−1)`. The fallback with recall adds exactly `r/n`. Expected trials are `r + n × p`. The script checks both probabilities and expected trials against all arrival orders for every legal positive sample size with two to eight candidates.

More generally, for any stopping time T using relative ranks alone, free recall gives `P(best seen) = E[T]/n`. Given a stop at step t, the relative ordering of the first t items reveals nothing about which set of t arrived. The best belongs to that set with probability t/n. Averaging over stopping times gives the result.

Now change the model. Suppose we can measure quality on a 0–1 scale, every new score is an independent uniform draw, and the goal is to maximize expected best score minus search cost. With current best b, one more draw has expected upside `(1−b)²/2`. With free recall this upside can only fall as b improves. For per-draw cost c, stop once `b ≥ 1−√(2c)` or the budget runs out. Under a 40-draw cap the mean count is `1 + z + … + z³⁹`, where z is the threshold.

| Cost in score units | Stop at score | Mean draws |
|---:|---:|---:|
| 0 | 1.00 | 40.00 |
| 0.0002 | 0.98 | 27.71 |
| 0.005 | 0.90 | 9.85 |

This is a simple instance of search with recall and a reservation value. The price of generating and testing a new idea still matters even when looking up the old one costs nothing. These exact calculations apply to their stated models. The Factory learns from results, so its proposals are correlated and its scores can be noisy.

</details>

## Reproduce the study

```sh
node benchmarks/recall/study.cjs
node benchmarks/recall/study.cjs --full
```

The short check verifies the exact probabilities, boundary cases, the 40-round training example, all 40 archived pilot pairs, a trace of measured serial test times and the first two new searches. The full check regenerates 1,000 searches per rule, matches the [primary ledger](pairs.csv), the [16 strategies](summary.csv) and the [paired differences](contrasts.csv), and prints the two summary tables. It reads local files only.

<details>
<summary>Study design, decision rules and limitations</summary>

### Make the comparisons fair

[model.cjs](model.cjs) independently reproduces the Factory’s [Python search](../../tools/iterate.py) and [acceptance tests](../../tools/research.py) at [6c7e375](https://github.com/bhaskar4006/engineering-factory/tree/6c7e375977796a832cd2cb464c331979b1f10509). It uses matching integer draws, policy proposals, schedule deduplication and ranking. It is isolated so experimental policies do not alter the Python runner or its locked evaluation.

[study.cjs](study.cjs) simulates builds whose forecasts omit startup time. Each training seed from 91500000 through 91500999 is paired with a validation seed exactly 1000000 higher. Each case compares the same jobs on the same workers. These seeds and the decision rules were set before running the 1,000 pairs. Both searches in an exchange pair lock all choices before either receives validation scores. Search cost is the prefix each rule would require. The study computes complete histories so we can see what stopping would miss.

The winner must cut median build time by at least 3%, reduce total time, avoid increasing the 90th percentile, and never slow a build by more than 10%. Rank passing options by median gain, breaking ties by lower total time. A miss means the incumbent did not change. With no qualifying incumbent, the patience rule searches up to the cap. A new record on the last allowed attempt resets patience.

- `full`, `record`, `fixed15`, `fixed28`, `patience`, `hybrid` and `swapped` share the same proposal order. The fixed controls truncate the 40-trial plan. Starting a new plan with a smaller cap would change its exploration phase. The 28-trial control rounds up the hybrid’s 27.5 mean cost on [40 earlier pairs](../exploration.csv).
- `record` matches the Factory’s optional first-record stop. `noRecall` uses the same stopping decision but retains the original baseline if no new record comes after 15. That deliberately narrow counterfactual passes 803 windows versus 976 with recall. It measures the value of that fallback only. There are other possible policies without recall.
- `hybrid4`, `hybrid` and `hybrid12` wait for 4, 8 or 12 misses after broad exploration. They averaged 20.4, 26.9 and 32.7 trials with 975, 975 and 974 passes. Eight was a test setting. We have no evidence it is optimal.
- `earlyFull` and `lateFull` switch the proposal strategy at 8 or 24 instead of 15 and still run 40 trials. `flexFull` narrows after at least 8 trials and five misses since a qualifying record, or at 24. These runs regenerate the proposal order. They passed 975, 974 and 974 times respectively. The corresponding `Stop` rows add the eight-miss rule. The flexible switch happened before 15 in 978 searches. Moving to trial 8 had a small estimated advantage over 15 (+0.036 points, unadjusted 95% interval +0.001 to +0.075). This was one of several exploratory comparisons. It needs a new replication before changing the default.

### Read the evidence

The [ledger](pairs.csv) records each paired search, its training records, stop counts, chosen rounds and held-out results. A pass is 1. Every reported benefit applies the fallback to zero after a failed check. In [summary.csv](summary.csv), `raw` reports the ungated mean, `recall` counts choices strictly earlier than the stopping trial, `first15` counts picks from the first 15, and `noChoice` counts baseline selections.

In [contrasts.csv](contrasts.csv), differences are first rule minus second in percentage points. We used 10,000 paired percentile bootstrap resamples of 500 adjacent two-search blocks, seed 94600000. This preserves the budget exchange in each pair. Hybrid versus full and hybrid versus exchanged timing are the primary comparisons. The other intervals are exploratory and unadjusted for multiple comparisons. Simulation uncertainty says nothing about transfer to another workload.

The hybrid picked the same schedule as the full search 593 times. The full search found a later training winner 407 times. Full alone passed validation in 7 pairs, hybrid alone in 12. For example, training seed 91500067 had a late improvement at trial 38 that the hybrid missed. Seed 91500090 had a later training improvement that failed validation. Both are in the ledger.

### Change the workload

The jitter probe multiplies actual durations by a random 60–140% per job, keeping forecasts fixed. Only 77 hybrid choices and 72 full choices still passed. Under perfect forecasts no candidate passed, because the baseline already had the missing information. These diagnostics use the same finalists and do not enter training.

On the [separate measured trace](../verification/README.md#when-ten-alternatives-fell-short), all ten alternatives missed the 3% training target. The best modeled gain was 0.262%. The reference schedule stayed in place. Recorded serial test times do not measure a live two-worker deployment.

Recall here means keeping prior measurements and choosing a saved winner for one final check. A rebuild, additional tests, a context switch or parallel agents can change the cost. Charge those explicitly in a real pilot.

</details>

## Sources and related ideas

- [Ferguson on the secretary problem](https://www.math.ucla.edu/~tom/Stopping/sr2.pdf) explains the single-choice model. [Weitzman’s search problem](https://doi.org/10.2307/1910412) and [a reservation-value derivation](https://github.com/david-engelmann/weitzman/blob/123d3e1db161c1360003ff6a8e16a928b8154544/docs/reservation-prices.md) give a better starting point when keeping the best observation is possible and more observations cost money.
- [scikit-optimize](https://github.com/scikit-optimize/scikit-optimize/blob/a2369ddbc332d16d8ff173b12404b03fea472492/skopt/callbacks.py) tracks improvement over a recent window. [Ray Tune](https://github.com/ray-project/ray/blob/03384c47b42c5a2aa812f7abd7dcc9a868ba18af/python/ray/tune/stopper/experiment_plateau.py) looks for a plateau among top results. [BoTorch](https://github.com/meta-pytorch/botorch/blob/4e860b7adf9ec60a4a996b6c045c60b5379872f1/botorch/optim/stopping.py) uses a moving average. Our benchmark uses a simpler count of trials since a qualifying improvement.
- [Makarova et al.](https://proceedings.mlr.press/v188/makarova22a.html) and [Optuna](https://github.com/optuna/optuna/blob/9fa7c90e431008144a828c90b4e09c5a347df06e/optuna/terminator/terminator.py) compare remaining opportunity with statistical error. That needs an uncertainty model. A streak of misses alone cannot establish convergence.
- [Karpathy’s autoresearch](https://github.com/karpathy/autoresearch/blob/228791fb499afffb54b46200aca536f79142f117/program.md) illustrates retaining useful experiments and reverting others. Here the unit of work is a simulated scheduling trial. We replayed data without running a model. [Strands Labs](https://github.com/strands-labs/ai-functions/blob/8f1485c2b685c83560bd91a0569cdf3af3176e75/docs/economics.md) explores how to compare the value of a new attempt with its model cost.
