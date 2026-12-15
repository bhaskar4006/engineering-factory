# The math behind the workflow

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

“Help the team spend less time waiting for tests. Keep every check.”

Give [`factory-goal`](tutorial.md#2-give-the-coordinator-one-goal) that intent and several designs may look promising. The harder part is finding out whether an improvement will survive a busy morning, a different machine or a change in how time is recorded.

Three decisions shape the experiment. Choose how long to explore. Decide what a useful gain would look like. Agree on a slowdown that would rule a proposal out, even if most people benefit.

[Budget the search](#how-many-ideas-are-enough) · [Try six tests](#which-machine-finishes-last) · [Measure the gain](#did-the-team-really-save-time) · [Change one assumption](#why-did-the-same-change-make-builds-slower) · [Protect a rule](#what-must-stay-true-on-a-retry) · [Choose a reviewer](#who-should-review-the-change)

<a name="when-to-stop-looking"></a>

## How many ideas are enough?

Suppose AI has tried ten ways to run your tests. The last three made no difference. Has it found the best one?

Three ties tell you what just happened. They cannot tell you what idea eleven will do. Statistical convergence means an estimate approaches a target as data accumulates. No universal number of trials guarantees it. First decide which question you mean.

| Question | What to count | How to decide |
|---|---|---|
| Could a different design work better? | Distinct approaches | Set a time or cost budget. Explore different approaches, then improve the strongest ones. |
| Can we trust this result? | Repeated measurements on comparable inputs | Decide what improvement would matter. Check the uncertainty and test the finalist on fresh inputs. |

Ten runs of the same design tell you about timing variation. They still count as one design.

Suppose two designs both average 10 seconds. One takes 9, 10 and 11 seconds. The other takes 1, 10 and 19. Their means and medians agree, yet one person waited almost twice as long. Sample variance measures that spread. For these three runs, the sample variances are 1 and 81 seconds squared.

A team might decide in advance that no run in this exercise should take more than 15 seconds. The second design would then fail. Extra runs can help estimate variation. They cannot tell you how long a customer should have to wait. That is a design decision.

### Where does the 37% rule come from?

Imagine interviewing 100 people for one job. You know the total. They arrive in random order, you can rank the ones you have met, and there are no ties. You must decide on the spot. You want the best person in the entire group.

Hire the first person and you have no comparison. Wait for the last and you have passed up 99 chances. A better strategy is to interview the first 37 without hiring, remember the strongest, then hire the first person who beats that standard.

This is the classic secretary problem, an example of optimal stopping. As the pool grows, the best fraction to observe converges to `1/e ≈ 36.8%`. Here `e ≈ 2.718`. It says nothing about how many attempts an AI needs to find the best design.

<details>
<summary>Why 1/e? See the probability and the curve.</summary>

Observe the first `r` out of `N`. Take the first later candidate who beats everyone seen so far. For `0 < r < N` the chance of picking the best is

```math
P_N(r)=\frac{r}{N}\sum_{k=r}^{N-1}\frac{1}{k}.
```

The best candidate is equally likely to appear in each position. If the best arrives in position `k + 1`, you are still free to choose them exactly when the strongest of the first `k` appeared in the observation group. That happens with probability `r/k`. Add the possibilities to get the formula.

For a large pool, let `x = r/N`. The probability approaches `−x ln(x)`, where `ln` is the natural logarithm. Its derivative `−ln(x) − 1` is zero at `x = 1/e`. The curve peaks there. Even the best strategy can miss the best person.

![The probability of choosing the best person peaks after observing 368 of 1,000 candidates under the hiring assumptions.](images/when-to-choose.png)

</details>

### What changes when we can go back?

Suppose 40 ideas arrive in random order. We sample 15 and stop at the next record. If we must decide immediately, the chance of selecting the best is 37.57%. Now keep a copy of the early favorite. If no later idea beats it, go back to it at the end. With exactly the same stopping times the chance rises to 75.07%. The extra 37.5 percentage points come from the cases where the best was among the first 15.

If inspecting all 40 is free and we can recognize the best perfectly, we can simply wait. In software, saving an idea can be cheap while testing the next one takes time. The [recall experiment](../benchmarks/recall/README.md#why-cheap-recall-changes-the-question) shows how the cost of a trial changes the answer. The percentages above describe the random-order puzzle. They do not predict an agent’s success rate.

### What can a software team borrow?

You can return to an early idea. Each result can inspire the next. The useful question is how to split a fixed budget between exploring different options and improving promising ones. This is the exploration–exploitation trade-off.

The [Factory experiment planner](iterations.md) rounds `0.37 × budget` up to a whole number to set a minimum for broad exploration. With 40 slots, try 15 different approaches first. Up to 25 remain for refinements. Keep an early winner if it still wins.

| Budget or pool size | Exact hiring cutoff | Software exploration minimum | Left for refinement |
|---:|---:|---:|---:|
| 10 | 3 | 4 | 6 |
| 32 | 12 | 12 | 20 |
| 37 | 13 | 14 | 23 |
| 40 | 15 | 15 | 25 |

The checkpoint tells us when to narrow the search. A separate stopping rule tells us when to finish. In the [recorded search](../examples/iterations/ci/rounds.csv), the first new leader after 15 was trial 16. A single miss at 17 would have ended a very short search. Trial 18 was better. With [eight misses allowed](iterations.md#try-adaptive-stopping-with-recall), the search stopped at 26 and kept 18.

That waiting period is called patience. It buys a chance to discover a later improvement. A quiet stretch cannot prove convergence. To choose a wait, [compare settings on the same problems](../benchmarks/recall/README.md#how-we-tuned-the-rule), then check the chosen rule on problems the search has never seen.

For cheap experiments you can [budget 32 or 37 distinct options](iterations.md#try-37-distinct-schedules). If a cost or safety limit interrupts a planned full search, report it as incomplete. For a routine fix, start with a failing test and skip the search.

## Why wait for the whole batch?

Suppose every idea is equally good and each has a 5% chance of looking like a breakthrough by luck alone. If 40 such comparisons are independent, the chance of at least one false alarm is `1 − 0.95^40`, about 87%. Shared workloads and adaptive proposals change that number. The lesson is simple. Save fresh evidence for one frozen finalist.

In the [paired example](confirmation.md) the target is more than 3% lower latency. On one workload the baseline takes 100 ms and the finalist takes 93 ms. The 7% gain clears the target. A result of 97 ms meets it exactly and counts as a miss.

Imagine the finalist beats the target on at most half of comparable workloads. How surprising would 12 or more wins in 16 independent pairs be? At the boundary we can count the possibilities like fair coin flips. There are `2^16 = 65,536` sequences. Exactly 2,517 have at least 12 wins.

```math
P(X \ge 12) = \frac{\sum_{k=12}^{16} \binom{16}{k}}{2^{16}} \approx 0.0384
```

That 3.84% is the one-sided exact binomial probability under the boundary assumption. It measures how unusual this many wins would be under that assumption. It cannot tell us the probability that a change is safe. This version of the sign test counts ties as misses. A slow outlier or a failed requirement can still veto the result.

After five misses only eleven wins remain possible. Stopping a losing attempt there is called curtailed sampling. [Checking every possible sequence](../benchmarks/evolution/results/early.json) gave the same advance decisions as waiting for all 16. An early lead still has to survive the entire batch.

The probability calculation needs representative, independent cases with a fixed rule. Several timings during one machine incident can all lean the same way. Treat them as one block or collect new evidence. [See how correlation changed the result](../benchmarks/evolution/README.md#when-the-score-is-noisy).

## Which machine finishes last?

Try a six-test puzzle. Two machines start together. Each runs one test at a time. Machine A gets one 10-second test. Machine B gets five 2-second tests. Both appear to have 10 seconds of work.

Now suppose each test takes one extra second to start. A pays that cost once. B pays it five times. The team waits for both machines, so the later finish decides how long the build takes.

| Where the tests run | Machine A | Machine B | Team waits |
|---|---:|---:|---:|
| Original split | 10 + 1 = 11 s | 5 × 3 = 15 s | 15 s |
| Move one short test from B to A | 11 + 3 = 14 s | 4 × 3 = 12 s | 14 s |

Same six tests. Same two machines. Moving a test saves one second. In scheduling, the time until all the work finishes is called the makespan. Here it is `max(A, B)`.

What if the clock already includes startup in those 10 and 2 seconds?

| Where the tests run | Machine A | Machine B | Team waits |
|---|---:|---:|---:|
| Original split | 10 s | 5 × 2 = 10 s | 10 s |
| Move the same test | 10 + 2 = 12 s | 4 × 2 = 8 s | 12 s |

The original split was already balanced. Moving a test now costs two seconds. Ask what the timer includes before changing the schedule.

[Try both clocks yourself](../examples/iterations/sensitivity.html). On GitHub, choose Download raw file and open the saved HTML file in your browser. It works offline.

<a name="how-to-check-a-speedup"></a>

## Did the team really save time?

The puzzle explains the idea. The [Factory simulation](iterations.md#experiment-1--improve-a-working-baseline) tested a scheduling rule on a larger set of builds. Here a build is one run of a group of tests.

1. Decide what counts as a win. Keep every test. Aim for at least 3% less waiting time on a typical build. Set limits for slow builds too.
2. Choose a rule using practice builds. The winner allowed an extra 3.626 seconds per test when estimating how to divide the work. That changed the plan. It added no delay to the tests.
3. Freeze the rule. Compare it with the current rule, called the baseline, on 40 new simulated builds. Saving examples until after the choice is called holdout testing.
4. Give both rules the same tests and machines on each build. These are paired comparisons. Neither rule gets an easier set of tests.

### How much time did one build save?

The [first pair](../examples/iterations/ci/results.json) took 57.964 seconds with the current rule and 54.867 with the new one.

| Question | Calculation | Answer |
|---|---|---:|
| How much sooner did it finish? | 57.964 − 54.867 | 3.097 seconds |
| What share of the original wait disappeared? | 100 × 3.097 ÷ 57.964 | 5.34% |

Try it with round numbers. Going from 100 seconds to 90 saves 10 seconds out of 100, or 10%. Going from 10 seconds to 9 also saves 10%. The longer build gives the team more seconds back.

### What happened on a typical build?

Calculate the percentage saved for each pair. Sort those 40 percentages from worst to best. With an even count, the two middle results share the job of representing a typical build.

| Position | Time saved |
|---|---:|
| 20th | 7.916% |
| 21st | 8.229% |
| Average of the two, using the unrounded values | 8.07% |

That middle value is the median percentage saved per build. If you add up all the seconds first, you get 8.39% saved overall. Longer builds carry more weight in the total. Pick the question that matters to your team before looking at the scores.

<details>
<summary>How precise is 8.07%? Read the confidence interval.</summary>

A single batch of builds gives an estimate. A different batch can give a different median. A confidence interval shows how much uncertainty the sampling method allows for.

A value at a particular position in a sorted list is an order statistic. Using the 14th and 27th gains gives an interval from 5.96% to 9.94%. That would clear a target of 3% under the assumptions below. If an interval spans your target, report the uncertainty. Plan a fresh comparison before deciding.

For independent, identically distributed, continuous gains, the count below the true median follows a binomial distribution with 40 trials and probability 1/2. The interval covers the median when 14 through 26 observations fall below it. Its exact coverage is

```math
P(14\le X\le 26)=1-\frac{2}{2^{40}}\sum_{j=0}^{13}\binom{40}{j}\approx 0.9615.
```

Across many samples under these assumptions, about 96 in 100 intervals made this way would cover the true median. The positions are whole numbers, so coverage can exceed the target of 95%. Outages, ties or changes in workload can invalidate these assumptions. Repeatedly checking until a result looks significant also changes the calculation.

</details>

<a name="why-a-better-median-can-lose"></a>

## Why did the same change make builds slower?

For example, a timer might start when the test begins, after its environment has loaded. Another might start when the machine begins preparing that environment. The same label, “test time”, would then mean two different things. The simulation kept the scheduling rule fixed and replayed the same 40 builds under three timing assumptions. This is sensitivity analysis.

| What did the scheduler know? | Typical build | Worst result | Decision |
|---|---:|---:|---|
| Startup was missing from the estimates | 8.07% less time | 0.28% less time | Consider a trial alongside the current system |
| Estimates already matched actual times | 5.08% more time | 14.19% more time | Keep the current rule |
| Timing varied by up to 40% in either direction | 5.52% less time | 11.06% more time | Keep the current rule |

In the second row, the new rule counted startup twice when dividing the work. That can move work away from a machine with many short tests, even when the original split was balanced. Nobody actually started a test twice.

In the third row, most builds finished sooner. Yet build 37 went from 55.727 to 61.891 seconds. That 11.06% slowdown broke the agreed 10% limit. A typical win can still leave someone waiting too long.

The simulation also required lower total time and no increase at the 90th percentile (p90). Sort each rule’s 40 times separately. The 36th time is p90 by the nearest-rank method. In the first row it fell from 76.005 to 71.147 seconds. For p95 use position 38.

Keep the current default. Check what your own timer measures before trying the new rule alongside it. These three comparisons reuse the same builds. For an independent replication, use fresh workloads.

<a name="what-a-retry-must-preserve"></a>

## What must stay true on a retry?

Speed is only useful if the software still keeps its promises. In the [checkout exercise](contracts.md), a valid \$5 coupon takes a \$30 order to \$25. A retry must leave the total at \$25.

Let `x` be the order, including which coupons have been used. Let `f` apply the coupon. Idempotence means `f(f(x)) = f(x)`. Applying it twice has the same effect as applying it once. Rejecting every coupon also passes that test. That is why the first discount needs its own test.

An invariant is a condition that must hold initially and after every step. Here `0 ≤ uses ≤ 1` for this coupon and order. Two requests can both read “unused” before either writes. This failing sequence is a counterexample. An atomic update makes the check and write indivisible.

Formal verification checks a precise rule against a model. The Factory example uses finite-state model checking. All nine reachable states in the corrected model satisfy the invariant. The two requests can interleave their read and update steps in `4! / (2! × 2!) = 6` orders. Those orders need not be equally likely. Test the real database operation separately.

<a name="what-a-score-can-decide"></a>

## Who should review the change?

Let AI improve its proposal. Give an independent evaluator control of the score. Check tests by name. A new passing test cannot make up for a missing required one.

Use risk-based review to decide who needs to look. You can multiply likelihood and impact ratings to help prioritize a queue. These are ordinal ratings. A score of six does not mean twice the risk of three. High-impact or uncertain changes need independent review. The [review tool](review.md) shows the evidence to a person. Repository rules still apply.

## Reproduce the example

The [recorded measurements](../examples/iterations/ci/results.json) are simulated. The search ran without AI. The [offline exercise](../examples/iterations/sensitivity.html) includes the six-test puzzle and the saved timings. With Node.js 20 or newer, run this from a trusted checkout to check both clocks and all three scenarios.

```sh
node benchmarks/sensitivity.mjs
```

[Try the pattern on a real change](pattern.md) · [Plan a search](iterations.md) · [See sources and assumptions](appendix.md#mathematics-statistics-and-team-design)
