# The math behind the workflow

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

**Use the question to choose the method.** You can use every idea on this page without an AI tool.

| Your question | Mathematical idea | Try it |
|---|---|---|
| Can a second request break a promise? | Idempotence, invariants and finite-state model checking | [Checkout walkthrough](contracts.md) |
| When should the search narrow? | Optimal stopping and the exploration–exploitation trade-off | [Try the hiring puzzle](iterations.md#compare-with-the-secretary-problem) |
| Does this change really help? | Paired comparisons, order statistics and confidence intervals | [Compare three assumptions](../examples/iterations/sensitivity.html) |
| Where could a typical result mislead us? | Percentiles and sensitivity analysis | [Examine the worst case](#why-a-better-median-can-lose) |
| Who should review the change? | Ordinal risk ratings and decision rules | [Check the policy](review.md) |

**Opening an HTML example on GitHub?** Choose **Download raw file** and open the saved HTML file in your browser. The examples run offline. You can also follow the calculations below on this page.

## What a retry must preserve

Let `x` be the complete order, including which coupons have been used. Let `f` apply this coupon to this order. **Idempotence** means `f(f(x)) = f(x)`. Applying it a second time has the same effect as applying it once.

Try a valid \$5 coupon on a \$30 order. After one request you want \$25. After two you still want \$25. An operation that rejects every coupon is idempotent too. The separate success example rules it out.

An **invariant** is a condition that must hold initially and after each step. Here it is `0 ≤ uses ≤ 1` for the same coupon and order. An **atomic update** makes the check and write indivisible. A **race condition** can appear when two requests read before either writes. A failing sequence is a **counterexample**.

**Formal verification** checks a stated property against a precise representation. The [checkout model](contracts.md) uses **finite-state model checking**. All nine reachable states in the corrected model satisfy the rule. Six possible orders of the read and update steps come from choosing which two of four turns belong to request A, or `4! / (2! × 2!) = 6`. They need not be equally likely in production. Test the database operation separately.

## When to stop looking

Imagine interviewing ten candidates. You can compare those you have seen, but a person you pass over is gone. In the **secretary problem** the number of people is known, the order is uniformly random and there are no ties. The aim is to maximize the probability of choosing the best person.

Observe the first `r` out of `N`. Take the first later candidate who beats everyone seen so far. For `0 < r < N` the success probability is

```math
P_N(r)=\frac{r}{N}\sum_{k=r}^{N-1}\frac{1}{k}.
```

The best candidate is equally likely to appear in each position. If the best arrives in position `k + 1`, you are still free to choose them exactly when the strongest of the first `k` appeared in the observation group. That happens with probability `r/k`. Add the possibilities to get the formula.

For a large pool, let `x = r/N`. The probability approaches `−x ln(x)`, where `ln` is the natural logarithm. Its derivative `−ln(x) − 1` is zero at `x = 1/e`. The curve peaks there. This is **optimal stopping**. The best observation fraction converges to about **36.8%** as the pool grows.

![Success probability peaks after observing 368 of 1,000 candidates under the hiring assumptions.](images/when-to-choose.png)

Software experiments can revisit early ideas. Feedback changes which option comes next. The Factory borrows the fraction as a **heuristic**. For a chosen budget `B` it initially explores broadly for `ceil(0.37 × B)` distinct options. The ceiling rounds upward. This changes how the search spends time, without proving which solution is best.

| Budget or pool size | Exact hiring cutoff | Software exploration minimum | Left for refinement |
|---:|---:|---:|---:|
| 10 | 3 | 4 | 6 |
| 32 | 12 | 12 | 20 |
| 37 | 13 | 14 | 23 |
| 40 | 15 | 15 | 25 |

For cheap experiments, [choose a full search](iterations.md#try-37-distinct-schedules) of 32 or 37 when justified. Count a retry as another measurement of the original idea. If a cost or safety limit interrupts a full search, mark it incomplete. A typo can go straight to its normal checks.

## How to check a speedup

**Try the [offline statistics exercise](../examples/iterations/sensitivity.html).** Start with setup missing. Move the slider to the lowest result. Switch to accurate estimates. Now try more variable timing. Decide whether the same schedule deserves a trial.

A **baseline** is the current way of doing things. A **holdout** is a group of cases reserved until you have chosen the candidate. A **paired comparison** evaluates both on the same input. This controls for differences between easy and difficult builds.

1. Compute `100 × (old time − new time) / old time` for each build. In the first [saved pair](../examples/iterations/ci/results.json), 57,964 ms became 54,867 ms. The build took **5.34% less time**. This measures elapsed time. Measuring how many such builds fit in an hour would give a different percentage.
2. Sort all 40 percentage gains, worst first. A sorted value at a given position is an **order statistic**. The two central values are 7.916% and 8.229%. Their average using unrounded values gives the **median gain of 8.07%**.
3. Add all the durations instead and the **aggregate** time saving is 8.39%. Longer builds carry more weight in that calculation. Choose the metric before the experiment.
4. Check the slow end separately. The **90th percentile (p90)** by the nearest-rank method uses the 36th of 40 sorted times for each schedule. In this run it fell from 76.005 to 71.147 seconds. The **95th percentile (p95)** would use position 38.

### How much precision do the numbers support?

The 14th and 27th sorted gains give **5.96% to 9.94%**. This is a sign-based **confidence interval** for the population median. If the gains are independent, identically distributed and continuous, the count below the true median follows a **binomial distribution** with 40 trials and probability 1/2.

The interval covers the median when 14 through 26 observations fall below it. Its exact coverage is

```math
P(14\le X\le 26)=1-\frac{2}{2^{40}}\sum_{j=0}^{13}\binom{40}{j}\approx 0.9615.
```

Across many samples under these assumptions, about 96 in 100 intervals made this way would cover the true median. The positions are whole numbers, so coverage can exceed the target of 95%. Real build times can share outages, contain ties or change over time. The calculation teaches the method. It cannot predict a different workload.

## Why a better median can lose

A **sensitivity analysis** changes an assumption and asks whether the decision would change. This simulation kept the selected schedule and reused the same 40 builds. It required at least a 3% median gain, lower total time, no rise in p90 and no single slowdown above 10%.

| Assumption | Median gain | Worst gain | Decision |
|---|---:|---:|---|
| Setup is missing from estimates | +8.07% | +0.28% | Consider a trial alongside the current system |
| Setup is already included | −5.08% | −14.19% | Keep the current schedule |
| More variation in timing | +5.52% | −11.06% | Keep the current schedule |

The last row passes the median target and breaks the slowdown limit. **Keep the existing default.** A new evaluation on fresh, independent workloads would test **replication**. Repeated looks at the same holdout can lead to **overfitting**.

## What a score can decide

**Self-evaluation** works best when an independent check controls the scoring rule. Compare named tests before and after. Gaining a passing test while losing another is still a regression.

A **risk matrix** can multiply two ratings, likelihood and impact, to order a discussion. The ratings are **ordinal**. A score of six cannot establish twice the risk of three. Required checks, independent peer review for high-impact or unknown changes and repository rules still apply. The [review tool](review.md) routes evidence to a human.

## Reproduce the example

The [saved measurements](../examples/iterations/ci/results.json) are simulated. The [offline page](../examples/iterations/sensitivity.html) embeds only the before-and-after times and calculates the displayed results locally. With Node.js 20 or newer, run the following from a trusted checkout to compare all three scenarios with the recorded results.

```sh
node benchmarks/sensitivity.mjs
```

[Return to the tutorial](tutorial.md) · [Use the pattern on a real change](pattern.md) · [Experiment design](iterations.md) · [Sources and limitations](appendix.md#mathematics-statistics-and-team-design)
