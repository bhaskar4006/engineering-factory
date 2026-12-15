# A promising idea gets one fair test

[Try it in two commands](../../docs/confirmation.md) · [First lesson](../../docs/tutorial.md) · [Sources and further reading](../../docs/appendix.md#search-and-confirmation)

December 15, 2026

The Factory tried to help a developer find out sooner that a build had failed. An idea surfaced by trial six. Its average across eleven projects looked impressive. Two of them accounted for nearly the entire gain. On an additional history the existing method worked better.

That changed what we shipped. The Factory keeps its current CI rule. For noisy metrics the optional research plan now separates finding a finalist from deciding whether the evidence supports it. A losing experiment can end as soon as it cannot pass. Every positive result waits for the full comparison.

## What happened on public CI histories?

Use the [recorded protocol](protocol.md) and the [frozen choice](results/choice.json) to follow the decision. The experiment reorders recorded checks and preserves every occurrence. If a build takes 100 seconds and the first failing check finishes at second 30, the score is 30%. Smaller is better. The total time to run all the checks stays the same.

| Replay | Factory chooser | Challenger | What to take away |
|---|---:|---:|---|
| Development, 8 of 9 histories with failed later cycles | 47.47% | 48.86% | The existing method is a strong control. |
| Confirmation, 11 new histories | 31.71% | 18.25% | The declared rule allows a separate pilot. |
| Same 11, weighting each failed cycle equally | 27.12% | 24.86% | The size of the apparent gain depends on weighting. |
| Three with at least 10 failed cycles in each window | 27.57% | 27.74% | The result reverses for the better-covered subset. |
| Additional Google history, 116 failed later hours | 0.54% | 1.40% | The existing method wins on this separate stress test. |

The primary score averages each project's mean equally. The first comparison used 269 failed evaluation cycles. The second had 260, with different orders on 69. The challenger won on four projects, tied on four and lost on three. Mean project p90 improved from 47.18% to 32.51%. The apparent improvement of 13.46 percentage points had a descriptive 95% paired project bootstrap interval from −1.00 to +33.06 points. Related projects and small samples limit that interval.

Two sparse projects, commons-csv and commons-dbcp, had five and two failed evaluation cycles. The former had no failed training cycle, so the chooser kept the original order on a tie. Removing those two projects as a sensitivity check leaves 18.12% versus 18.01%. The alternate weighting, coverage filter, exclusions and Google check came after the primary result. None altered the frozen candidate. There is too little evidence to replace the default.

[Development rows](results/development.csv) · [Confirmation rows](results/confirmation.csv) · [Bootstrap and p90](results/confirmation.json) · [Sensitivity checks](results/stress.json) · [Google row](results/google.csv)

## How the search worked

The control mirrors [the local CI lab](../../docs/lab.md). Each project uses its earliest 60% of cycles to choose among recorded order, shortest check first and smoothed failures per second. It minimizes total time to the first failure on training failures. Priorities remain fixed for the later 40%. The [parity test](../../tests/test_evolution.py) compares the control with the Factory on its complete example.

The candidate rules vary how much history to use for failures, smoothing, the weight of duration, the weight of exposure and whether failures share credit. A rule ranks each known check by

```text
(prior + failure credit) / (mean duration ^ cost power × observations ^ exposure power)
```

The finalist gives one unit of credit to each failed cycle. If four checks fail, each gets a quarter. Add one to the accumulated credit and divide by mean duration. This avoids counting a single failing build as four independent incidents. It can also dilute a consistently useful failure signal.

Each search began with 15 different fitted priorities. This is the optional 37% planning checkpoint rounded up for 40 slots. We compared stopping there with three ways to propose the next 25. The score on development histories guided proposals. No proposal saw confirmation results.

| Method | Distinct orders per run | Median best development score | Runs beating the checkpoint | Duplicate draws across 37 seeds |
|---|---:|---:|---:|---:|
| Fixed checkpoint | 15 | 48.864% | — | 0 |
| Random variations | 40 | 48.679% | 30/37 | 27 |
| Mutate one leader | 40 | 48.679% | 36/37 | 441 |
| Combine the leader with a project specialist, then mutate | 40 | 48.690% | 36/37 | 138 |

Random variations and one leader tied at full precision. The declared tie-break picked random. Its most frequent winning rule appeared in only 7 of 37 runs and was the same as the checkpoint winner. No method earned a general advantage. The 37 seeds measure variability in proposals. They reuse the same projects. Repeated checkpoint rows represent a single fixed control.

The [search](search.py) scored 849 distinct parameter settings across all runs, caching repeats. Within a run it counts different priority tiers fitted on the training histories, even if two priorities happen to give the same result on later cycles. A duplicate draw is recorded and retried. Equal measured budgets allow different proposal work. These are data-only searches inspired by program evolution. No language model or external framework was run head-to-head.

[All runs](results/search.csv) · [One complete 40-trial record](results/ledger.csv) · [Rankings](ranking.py)

## When the score is noisy

A second, [separately planned experiment](confirmation-plan.md) tested how to judge the finalist. It simulated 120,000 searches across 12 scenarios. Each search selected the best observed score among 40 ideas. The finalist received 16 fresh paired measurements. We asked whether it reliably beat a 3% gain. The table shows how often each rule advanced the idea in 10,000 searches per column.

| Decision rule | No real gain | True gain exactly 3% | True gain 6% |
|---|---:|---:|---:|
| Use the highest search score | 100% | 100% | 100% |
| Try one fresh pair | 22.80% | 49.65% | 76.81% |
| Require the fresh average to exceed 3% | 0.09% | 49.79% | 99.88% |
| Check the same 5% test after each pair from pair five | 0.05% | 8.61% | 77.31% |
| Test once after the full batch | 0% | 3.56% | 70.81% |

Here every idea has the stated true gain. Independent Gaussian noise has a standard deviation of four percentage points. An idea exactly at the target falls short of the strict requirement to exceed it. Rates here are simulated. Even an observed zero does not rule out error. The largest Monte Carlo standard error per cell is 0.5 percentage points.

Only the final rule held false advancement below the predeclared 5% ceiling for both independent noise models. The second model used a 90/10 mixture of standard deviations 2 and 12. Its boundary rate was 3.62%. The price is missed gains. In the first model the rule passed 70.81% of genuinely useful cases. When only four of 40 candidates were useful, search itself picked a useful one 67.65% of the time.

The same rule advanced 29.37% of boundary cases when pairs shared half their noise variance. A shared incident can fool the whole batch. Collect independent cases or group related measurements before using the test. The simulation assumes credible checks and omits an additional worst-case veto. The [local tool](../../tools/confirm.py) also enforces the declared loss and required checks.

[Full results](results/noise.csv) · [Decision](results/noise.json) · [Simulation](noise.py) · [Math lesson](../../docs/math.md#why-wait-for-the-whole-batch)

## Save effort on losing attempts

In the [follow-up](early-exit.md), 12 of 16 independent pairs must beat the target. Five misses make that impossible. Early rejection and the full test gave identical advancement decisions on all 65,536 possible win/miss sequences.

| Chance that one pair beats the target | Full batch | Expected pairs with early rejection | Expected pairs with two planned looks |
|---:|---:|---:|---:|
| 25% | 16 | 6.67 | 16.00 |
| 50% | 16 | 9.90 | 15.97 |
| 75% | 16 | 14.78 | 15.20 |
| 90% | 16 | 15.96 | 12.56 |

At 50%, the exact test advances 3.84% of cases. Early rejection saves 38.1% of confirmation measurements on average at that boundary. The two-look alternative can accept eight straight wins or 12 of 16. Its exact boundary probability is 3.98%. It saves more when improvements are common, but can miss a late regression. We chose full evidence for positive results.

These counts describe optional measurement pairs only. Search, setup, required checks and review still cost time. A partial result cannot authorize a change.

[Exact and simulated costs](results/early.csv) · [All sequences](results/early.json) · [Enumeration](early.py)

## Reproduce the results

Use Python 3.11+ and the standard library in a trusted Factory checkout. The simulation and tests need no downloads.

```sh
out=$(mktemp -d)
python3 -B -m unittest tests.test_confirm tests.test_evolution
python3 -B -m benchmarks.evolution.noise "$out"
python3 -B -m benchmarks.evolution.early "$out"
```

For the full replay, [review the source manifest](sources.csv). It lists 74 public inputs with pinned URLs, file names and SHA-256 digests. Respect the source terms. Raw histories stay outside the repository. To download into a fresh temporary directory with curl and sha256sum on Linux, use the same shell.

```sh
data=$(mktemp -d)
mkdir "$data/commons" "$data/extra" "$data/ui"
(
  set -eu
  tail -n +2 benchmarks/evolution/sources.csv |
  while IFS=, read -r name digest url
  do
    curl -fsSL --proto '=https' --retry 2 "$url" -o "$data/$name"
    printf '%s  %s\n' "$digest" "$data/$name" | sha256sum -c -
  done
)
```

Proceed only after every hash matches. The Google archive is about 178 MB. Its replay can use over a gigabyte of memory. Run in order. Check the frozen selection before proceeding to confirmation.

```sh
python3 -B -m benchmarks.evolution.study development "$data" "$out"
cmp "$out/choice.json" benchmarks/evolution/results/choice.json
python3 -B -m benchmarks.evolution.study confirmation "$data" "$out"
python3 -B -m benchmarks.evolution.stress "$data/google-test.csv.gz" "$out"
diff -qr benchmarks/evolution/results "$out"
```

Python 3.12 and 3.13 produced identical output files in the recorded runs. Using the same data again verifies the computation. A new research decision needs new data. The manifest lists each file’s SHA-256. Project digests in the development and confirmation reports hash the concatenated binary file digests in input order. The Google report records the raw archive digest.

### Data notes and limitations

- [ABB Paint Control and IOF/ROL](https://bitbucket.org/helges/atcs-data/src/85bae8b6dd58ef7d49c4c15690ba628a5187d4f7/) use the test name, numeric cycle, approximate duration in ms and recorded verdict. [LexisNexis](https://github.com/ai-se/Data-for-automated-UI-testing-from-LexisNexis/tree/1a90f1a16429a8d77d7446e342bcccd40b0a7530/results) uses 54 dated snapshots. Timeouts count as failures.
- [Six Commons histories](https://github.com/moji1/tp_rl/tree/6a392a752a125a69ffd9613f32b93ca65fe11c33/data) and [eleven confirmation histories](https://github.com/yifan-CodeDir/ml-citcp/tree/c550aae12480dfeae7413d15290a74be8389dc85/data/origin) use first appearance of cycle IDs, class names, current failure counts and time in seconds. Durations have a 1 ms floor. Commons imaging has no failed later cycles. It stays in the table with no score. Eight of the 17 failed Commons development cycles have only one recorded check.
- [The reader](history.py) preserves file order within each cycle. [The replay](ranking.py) leaves unseen checks in their recorded slots and preserves repeated observations in order within each name. It never supplies an outcome for an unobserved check. Real test dependencies, prior selection, parallelism and timing effects may invalidate a serial replay.
- [The Google stress test](stress.py) groups raw shard rows by test, change and stage, sums their timings and marks any failed shard. It uses calendar hours of first launch, following the [published conversion](https://api.bitbucket.org/2.0/repositories/HelgeS/atcs-data/src/85bae8b6dd58ef7d49c4c15690ba628a5187d4f7/convert_gsdtsr.py). The raw archive yields 1,260,618 groups, one more than the source overview reports. We kept all groups. These hours serve as synthetic cycle boundaries across many changes.

[Research sources](../../docs/appendix.md#search-and-confirmation) · [Try a real project](../../docs/confirmation.md)
