# How we chose a faster way to verify the factory

Waiting for every check to finish gave the team a goal for the Factory itself. Shorten the wait, preserve the same checks and measure what the extra parallelism costs. The results below explain why the faster mode remains a choice.

For the whole factory suite on a trusted checkout with two spare CPU cores, try the optional command below. For a single-file edit, run its focused tests first.

```sh
python3 verify.py --jobs 2
```

The usual command is still `python3 verify.py`. The option runs just the offline Python suite in two processes. Optional Docker and Claude Code validators still run separately, in order. No timer, telemetry, model, or new dependency is involved. The [Docker patch comparison](../README.md) measures a different command.

## Results for the actual command

We compared complete calls of `python3 verify.py --json` with and without `--jobs 2`. Both modes used a frozen [458-test checkout](https://github.com/bhaskar4006/engineering-factory/tree/92cd225a8e530c2d6d28d102a853982cde79fb02). Each pair used the same interpreter. Preparation, discovery before each measurement and subsequent file checks were outside the timed interval. Startup, discovery inside the command, tests, validation and process exit were timed.

| CPython | Faster pairs | Median seconds, one → two | Median paired reduction | p95 seconds, one → two | CPU change |
|---|---:|---:|---:|---:|---:|
| 3.12.14 | 40/40 | 18.79 → 11.42 | 40.6% | 23.43 → 12.94 | +11.4% |
| 3.13.5 | 12/12 | 19.29 → 11.71 | 39.2% | 23.31 → 14.25 | +10.5% |

The CPU column is the change in total process CPU time summed over the repetitions. Compare that cost with time saved on the critical path. Percentages come from the individual pairs. The two median time columns are calculated independently. The 12-run nearest-rank p95 is the maximum.

**Scope.** These measurements concern this suite on one Linux host with four CPUs of quota. Two low-load, finite tracker tests were running in the background. Changes to the tests, operating system, storage, CPU limits or process load can change the result. This study cannot estimate feature delivery speed or an engineer’s productivity.

### Repeat the analysis offline

```sh
python3 benchmarks/verify_timing.py
```

The [analysis](../verify_timing.py) rebuilds the earlier search and checks orders, positive timings, coverage metadata and comparison rules. Look for `offer_two_workers` in the output. The earlier `worker_trial.preferred` is only an intermediate choice. Recorded observations come from the [3.12 run](py312.jsonl) and [3.13 run](py313.jsonl). The [first](py312-pin.json) and [second](py313-pin.json) manifests include the same source fingerprint and digest of sorted test names.

For each command the study checked its exit code, interpreter, reported test count, PASS for the suite, SKIPPED for both optional validators and the unchanged checkout. The study repeated standard discovery before each command and recorded the digest of discovered IDs. The ordinary command reports a count. Only the two-worker command also compares its executed case IDs with the discovered ones. The records cannot prove which assertions ran or that a suite detects all faults.

## How the strategy earned a trial

1. **Calibrate once.** On [the original 432-test revision](https://github.com/bhaskar4006/engineering-factory/tree/d975850743bc4ec28f33808c97182357b58d8782), record the elapsed milliseconds per test module in one serial pass. Round to at least 1 ms. Keep the resulting [costs](calibration.json) fixed. Record ten further serial runs for training and ten later ones for validation. All 21 [profiles](profiles.jsonl) use the same test inventory.
2. **Make a prediction.** Use the five built-in [research strategies](../../docs/experiments.md) against a simple alternating assignment of sorted module names. Only the training winner sees the holdout. The winner, `snake`, sorts modules by expected duration from longest to shortest and alternates direction in each row. The first six modules go to workers 1, 2, 2, 1, 1, 2. The predicted median reduction against alternating assignment was **29.3%** across ten held-out runs. That model omits process startup and contention.
3. **Test the prediction.** Run 42 fresh, counterbalanced blocks. Each block includes serial (S), alternating (C) and the selected order (R). Use each of the six permutations once per set of six blocks, shuffling with seed 46357. Include all 126 [worker observations](workers.jsonl). The trial runner rebuilt a standard unittest suite even in S. It verified the exact combined IDs across the workers and required complete, successful results. The records preserve the combined digest and group sizes. They do not contain a per-worker list of IDs.
4. **Decide before offering the option.** Require at least 15% median paired wall time reduction against serial, no p95 increase, and no more than 35% additional CPU. To justify scheduling by module cost, also require at least 8% against alternating, no p95 increase and no more than 10% additional CPU. For the actual commands, apply the original serial criteria separately to each interpreter. In each four-pair group shuffle two of each order with a seed of 652901, starting a new generator for each interpreter. Include all pairs.

| Earlier worker comparison | Faster blocks | Median paired reduction | CPU change |
|---|---:|---:|---:|
| Alternating vs serial | 42/42 | 24.6% | +7.2% |
| Selected vs serial | 42/42 | 43.1% | +10.5% |
| Selected vs alternating | 42/42 | 24.8% | +3.0% |

These earlier timings include worker startup and test execution. They exclude the final parent inventory checks and logging. This difference is why we also measured the actual command.

## What to check before using two workers

- The [worker](../../tests/suite_worker.py) discovers the whole suite independently in each process. Both must see the same ordered module and case list. The parent reconstructs the assignment. Every expected ID must start and report success once on its assigned worker. A missing case, duplicate, skip, expected failure, malformed group, or divergent discovery fails verification.
- One worker owns a whole module, including its fixtures. New modules use a 250 ms default. Assigning T cases in M modules takes O(T + M log M) time and O(T + M) memory in the normal dictionary model. Test execution and module imports have their own costs.
- Temporary homes and temporary directories are separate. The workers share the checkout, host, ports and available cores. Use serial execution for order-sensitive cases, import side effects, tests writing shared files, custom suites, exclusive resources or small machines. Run `python3 -m unittest discover -v` to investigate a failure.
- Both processes import all test modules. Run only code you trust. The flag targets the factory’s own checks. It cannot automatically certify another project’s tests as safe to parallelize.
- Keep the default when extra process cost outweighs saved wait time. To test another suite, first record its real dependency constraints and compare complete runs under its normal load.

## When ten alternatives fell short

Could the [research loop](../../docs/iterations.md) improve an already balanced schedule? We measured the [526-test revision](https://github.com/bhaskar4006/engineering-factory/tree/43deb9233d841b7ccc0dfb8ea15341df6f36818b) on one Linux host using CPython 3.12.14. The best alternative in training, trial 8, cut modeled median time by **0.262%**. The minimum was 3%. All ten fell short. We kept the reference.

```sh
python3 -m benchmarks.replay_exploration
```

The [replay](../replay_exploration.py) checks the [54 recorded runs](exploration-timings.jsonl), rebuilds all four windows and compares the original training and calibration commitments. It does not rerun the tests.

1. **Measure.** Run all 526 tests serially in a fresh process with a clean temporary home for each pass. Match the sorted test names by SHA-256. Stop on any failure, skip or inventory change. Sum elapsed time between `startTest` and `stopTest` for each of 35 modules. Round to the nearest millisecond, with a minimum of one. Discovery and module fixtures are outside those module times. The separate `cost_ms` field includes discovery.
2. **Forecast.** Start each window with a separate measurement. Forecast each next run from the previous measurement in that window. Ten training, ten first evaluation, twenty calibration and ten final evaluation cases require 54 runs. Neighbors share one timing observation within a window. The four windows share none.
3. **Choose.** Model two identical workers and use `refine` as the comparison. Explore four distinct alternatives first. Allow an early stop on a new qualifying record after four. Require a median reduction of at least 3%, lower total time, no increase in the 90th percentile and no slowdown above 10%. Record the selection before collecting the next window. Freeze calibration before collecting the last window.
4. **Check the fallback.** The first evaluation kept the reference and the final evaluation retained it. Comparing the reference with itself yields zero gain. Neither evaluation tells us how a discarded alternative would have performed.

The serial durations reflect real tests and varying host load. The two-worker estimates omit startup and contention. This experiment uses a different baseline from the earlier serial comparison. It changes neither the verification command nor any pipeline.
