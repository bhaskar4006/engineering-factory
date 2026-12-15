# Does running two checks at once help?

Two independent checks can run together. Whether that gives a developer their time back depends on the machine and the work. This study compares paired runs of `factory.py check` and its Docker containers. For the separate offline test suite in `verify.py`, see the [verification experiment](verification/README.md).

On one Linux machine the optional `--jobs 2` run took less time in **32 of 40 pairs**. The median reduction within a pair was **25.5%**. Eight runs slowed down. The [repeat run](local-checks-repeat.csv) with stronger acceptance checks reduced time by a median **23.9%**, with 30 faster and ten slower pairs. Both sets of forty produced matching verification decisions and expected outcomes. The default remains one worker. Use two only if the machine has spare capacity.

To decide how long an agent should keep looking, [compare 1,000 searches with recall](recall/README.md), [see how a shorter plan did on 2,000 fresh cases](recall/README.md#how-we-tuned-the-rule) or [replay your own search](recall/README.md#replay-a-search).

When a search produces a winner, [check whether it travels to another project](evolution/README.md). The study compares three search methods, five ways to confirm a noisy gain and an early exit for losing attempts.

## Reproduce the analysis

The first run used commit [820693e](https://github.com/bhaskar4006/engineering-factory/commit/820693e099e6a4c2820d12339cdeac5ae273d255) with the second Unicode acceptance check. From the factory root, check the [raw timings](local-checks.csv) without starting Docker.

```sh
python3 benchmarks/summarize.py benchmarks/local-checks.csv
python3 benchmarks/summarize.py benchmarks/local-checks-repeat.csv
```

See the [measurement plan written before the run](protocol.md). In that plan “the faster schedule” means the two-worker candidate. The harness alternates which one runs first for each scenario. It makes no assumption about which one wins. One block exercises the harness. Ten blocks are needed for a decision.

| Scenario | Pairs | Faster with two | Median with one | Median with two | Median paired reduction |
|---|---:|---:|---:|---:|---:|
| Good patch | 10 | 9 | 8.17 s | 5.69 s | 23.4% |
| Good patch and design examples | 10 | 10 | 12.99 s | 9.19 s | 32.1% |
| Breaks an existing behavior | 10 | 7 | 8.10 s | 6.56 s | 27.5% |
| Base already passes | 10 | 6 | 4.36 s | 3.56 s | 12.1% |
| All pairs | 40 | 32 | 8.17 s | 5.92 s | 25.5% |

Each percentage uses the median of the individual relative reductions. The table's time columns have separate medians. The pooled nearest-rank p95 was 14.978 s with one worker and 10.209 s with two. The median reduction was 27.4% when serial ran first and 23.7% in the reverse order. All planned timing criteria passed. The reader rejects incomplete data and unexpected case order or verdicts. It cannot authenticate a CSV.

## What changed on repetition

For the second run we kept the same plan, item order, pinned image and host. We used the [stronger preservation check](../docs/comparison.md) and expanded label normalization in the design validator. These inputs match [15b07e2](https://github.com/bhaskar4006/engineering-factory/commit/15b07e2a6664005e31abd1abbe107feeadb83627).

| Scenario | Faster with two | Median with one | Median with two | Median paired reduction |
|---|---:|---:|---:|---:|
| Good patch | 7 / 10 | 8.38 s | 7.11 s | 15.4% |
| Good patch and design examples | 10 / 10 | 15.00 s | 8.89 s | 39.0% |
| Breaks an existing behavior | 8 / 10 | 8.39 s | 7.49 s | 22.5% |
| Base already passes | 5 / 10 | 4.22 s | 4.04 s | 2.1% |
| All pairs | 30 / 40 | 8.39 s | 7.06 s | 23.9% |

The repeated p95 was 15.953 s with one worker and 10.864 s with two. Median paired reductions were 17.7% when one worker ran first and 29.3% when two ran first. The timing criteria held. Starting a second worker helped most consistently when checking the extra design examples. On a base that already passed, the short runs were close to a toss-up. The same physical host, test orders and task family limit generalization. These runs measure elapsed time. Additional parallel resources may increase cost.

## Reproduce the exercise

Use the pinned image in [pilot.json](../pilot.json) and [these setup steps](../docs/onboarding.md#3-bring-your-own-patch) on a trusted clone. The trial host had a four-core CPU quota and a 16 GiB memory limit. Each container had one CPU, 256 MiB and no network. Docker startup and receipt writing are included. Each complete run used 320 containers across 80 invocations.

```sh
mkdir -p reports
python3 benchmarks/checks.py --blocks 10 --out reports/full.csv && \
  python3 benchmarks/summarize.py reports/full.csv
```

With two workers, regression and acceptance checks of the **same** revision run separately at the same time. Both base results must match expectations before any candidate check starts. The optional visible examples then compare two independent copies. Verdicts, exit states, case sets and selected input identities are checked. Durations and incidental log text can differ. A failed comparison stops the exercise. Keep every failure visible and diagnose it before starting a new measurement.

This small fixture measures the local Docker check on a single host. It gives no estimate of writer productivity, CI queue time, cost savings or production quality. A busy machine, very cheap tests or longer builds can change the result. Repeat on representative work with a defined CPU and memory budget.
