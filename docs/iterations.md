# How many ideas should you try?

The first idea is often the easiest to explain. That makes it easy to spend the whole afternoon improving it. When the choice of design matters, decide in advance how many distinct alternatives you can afford and set aside fresh cases for the winner. For a routine fix, start with a failing test.

Ten designs explore ten possibilities. Ten timings of one design help estimate variance. Neither count guarantees convergence.

A useful lesson comes from optimal stopping, illustrated by the secretary problem. Imagine a fixed number of interviews in random order. You can rank candidates without ties and every decision is final. In a large group, use roughly the first 37% to learn what good looks like. Then choose the first person who beats everyone you have met.

Software lets you keep an early winner. The Factory borrows the fraction to balance exploration and refinement. It rounds 37% of your planned options up to set a minimum for exploration. [See what converges to 1/e](math.md#how-many-ideas-are-enough). You decide whether 37 attempts are worth the cost.

## Plan an experiment in any project

```sh
python3 tools/iterate.py explore --budget 10
```

This prints a plan. Start with the current behavior, a success measure, a limit on time and cost, and a fresh test to reserve. You can also [give your assistant the budget](portable.md#plan-an-experiment). The skills propose a plan. You run your project’s tests.

| Distinct options budgeted | Explore at least | Left for refinement |
|---:|---:|---:|
| 5 | 2 | 3 |
| 10 | 4 | 6 |
| 20 | 8 | 12 |
| 32 | 12 | 20 |
| 37 | 14 | 23 |
| 40 | 15 | 25 |

For example, compare four ways to group a slow test suite. Keep the same workers, tests and inputs. Count each distinct assignment you measured once. Exclude the current assignment and retries. Keep the best result that passes every check, including an early one. If you hit a limit before the minimum, stop and report inconclusive. Check any winner once on fresh examples.

### Record your own results

Record cost, score and worst case for each option. Keep the current version as a control. If measurements vary across runs, [compare one finalist on a fresh batch](confirmation.md). The stopping rule for the search no longer applies once you begin confirmation.

Choose Compare your own experiments on the page from `python3 start.py`. The worksheet accepts measurements from any stack. Run the checks in your own environment first.

Opening it from GitHub? The [worksheet file](../examples/research/worksheet.html) shows source code on GitHub. Choose Download raw file, save it as `worksheet.html` and open it in a browser. If you already have the repository, open `examples/research/worksheet.html` directly. No server or account is needed.

1. Choose Try sample data. Four measurements cover only three options. The fastest one skipped a required check.
2. Record Smaller batches at 215 with all checks passed. The fourth option meets the minimum. Choose it for a fresh test.
3. On new inputs, enter 310 for the current version and 221 for the new one. Mark the checks passed. Read the note, then try a failed check in a separate run.

For your own experiment, set the metric, required behavior, current result, target and budget before entering measurements. Pick a higher target for throughput or a lower one for latency. Use the same option name for a retry. The worksheet uses the least favorable measurement and excludes an option if any required check failed. Ties favor the first entry.

Copy the note before closing or refreshing. Include the evidence in your existing review. The worksheet cannot detect renamed ideas, verify measurements or tell whether you reserved fresh data. Keep private data out. No changes are made to your project.

## Run a search offline

```sh
python3 tools/iterate.py train reports/trial --budget 10
```

This measures different ways to schedule the same checks on simulated builds. Use a new folder for each run. Choose a budget from 2 to 40. The runner gives more weight to exploring new assignments for the first four of ten trials. It then focuses on promising choices. A swap of equivalent worker labels leaves the same groups, so it counts only once. The runner records the rule, history and selected policy before final testing.

By default the runner uses the full budget. To stop early, choose one flag before starting. Both keep the best qualifying result from any round.

| Rule | When it stops | What the ten-trial demo does |
|---|---|---|
| `--stop-on-record` | At the first new qualifying leader after broad exploration | Trial 4 qualifies. Trial 9 beats it, so stop and keep 9. |
| `--patience 3` | After three consecutive distinct trials fail to beat a qualifying leader after exploration | Trials 5, 6 and 7 miss. Stop at 7 and keep 4. The search never sees 9. |

With no qualifying leader, both keep searching up to the cap. The [Python builder](agent.md) has its own limit of one to three patch attempts.

Run `python3 tools/iterate.py demo --budget 10` for the full simulation, including fresh checks. For real build history, use [separate windows](#reproduce-with-private-ci-data). No command here changes your pipeline.

### Try 37 distinct schedules

This example sets its own budget. Choose a smaller one when trials are costly.

```sh
python3 tools/iterate.py demo --budget 37
```

The offline search explores broadly for 14 trials, then uses feedback to concentrate on promising ideas until the budget runs out. Changing worker names or retrying an assignment cannot count as a new idea. See `rounds.csv` in the new report folder for each decision.

| What happened in the simulation | Why it matters |
|---|---|
| Trial 1 reduced median time by 6.54%, but one build took 10.12% longer. | The agreed slowdown limit was 10%. The runner rejected it. |
| Trial 15 set a new record after the initial 14. Trial 16 beat it. | Trial 16 stayed ahead for the rest of the search. |
| On 40 fresh simulated builds, the median percentage of time saved per build was 8.07%. | The time estimates in this example omitted setup work. |
| With accurate estimates, builds took 5.08% longer at the median. | The rule counted startup twice when dividing the tests. Keep the existing pipeline and test any proposed change alongside it first. |

This is an algorithmic search over simulated test assignments. It uses no model calls. The 40-trial report below reuses the same simulated builds, so it provides a different search path on the same problem. [Explore a goal with AI](ai-research.md) for work outside this example.

## Compare with the secretary problem

On the page from `python3 start.py` choose Try the secretary problem. Slide the budget from 40 to 10. The exact cutoff for ten candidates is three. The factory rounds the approximate fraction up to four. Compare the next record with the best option still available at the end.

| Recorded trials available | Observe first | Take the next qualifying record | Remember the best qualifying result |
|---|---:|---|---|
| 10 | 3 | Round 4 | Round 4 |
| 40 | 15 | Round 16 | Round 18 |
| 40 | 18 by hand | No later improvement | Round 18 |

The replay keeps the original 40-trial order. Its first ten trials can differ from a new ten-trial search, which starts focusing sooner. The sliders never rerun a build, lower the actual minimum or change the saved winner.

<details>
<summary>Replay from a terminal</summary>

```sh
python3 tools/iterate.py replay
python3 tools/iterate.py replay --budget 10
python3 tools/iterate.py replay --observe 18 --json
```

Choose a replay budget from 1 to the number of trials recorded. Set `--observe` from zero to one less than the budget, or use the exact classic cutoff. For your own saved training history, add `--local FOLDER COMMITMENT` using the private training directory and original digest. Use only a trusted record. The first line of results describes the original plan and actual trials. The remaining comparison uses only the recorded trials. If a 40-trial run stopped after 16, the replay can compare at most 16. It cannot authorize a release.

</details>

## Is stopping early worth it?

In [40 paired simulations](../benchmarks/exploration.csv), stopping on the first qualifying record after 15 saved a median of 19 out of 40 trials. Both strategies chose the same schedule in 20 pairs. Each passed the fresh checks in 39 pairs, with different failures. The full search did better on median time in 10 pairs, early stopping in 10, and the other 20 tied.

Choose the stop rule up front. Keep the full search when trials are cheap. When they are expensive, consider the early stop and still reserve the fresh check. The experiment measures simulated schedules. Your costs and results can differ.

<details>
<summary>Reproduce the comparison</summary>

Run `python3 -m benchmarks.exploration` from the project root. The [script](../benchmarks/exploration.py) fixes both strategies, trains on the same 40 synthetic builds per pair, then generates 40 new builds after both selections. No windows overlap. The script prints a CSV and a summary. Read the pass columns as well as the median. A high median gain can still hide a large slowdown on one build.

</details>

### Try adaptive stopping with recall

Recall means you can return to an earlier idea. Patience sets how long to keep looking for a better one. Decide both before you see the results.

From the Factory root, print a plan, then try it on simulated builds. The demo writes a new local report. It uses no models or live CI.

```sh
python3 tools/iterate.py explore --budget 40 --patience 8
python3 tools/iterate.py demo --budget 40 --patience 8
```

The first 15 trials explore broadly. Trial 16 improves the result, then trial 18 improves it again. Trials 19 through 26 all miss. The search stops at 26 and keeps 18, the same choice as the full 40. The fresh test passes. The stress tests still expose slowdowns when the timing assumptions change.

`--patience K` accepts a positive whole number. Start counting after the checkpoint with a qualifying leader. Each better qualifying option resets the count, even on the last permitted attempt. If K uses all the remaining slots, there is no opportunity to stop early. The saved training record includes the rule. Validation and replay check it.

### Tune the rule on your own work

Choose a cost target and an acceptable quality loss first. Compare settings on the same completed development histories. A recorded order can test a different stop time. When a new budget changes what the search proposes, rerun the search. Freeze one setting and check it on fresh histories.

With Node.js 20+, compare several waits on the saved 40-trial history. The last column shows the first later improvement each rule would miss.

```sh
node benchmarks/recall/replay.cjs --sweep
```

We [compared 40 settings](../benchmarks/recall/README.md#how-we-tuned-the-rule) this way. On 2,000 fresh simulated searches, `--budget 10 --patience 1` averaged 5.08 trials versus 23.98 for `--budget 40 --stop-on-record`. It passed 1,936 checks versus 1,947. It saved search effort at a small observed cost in passes. A task with late breakthroughs may need a much longer wait.

[Use a completed search or your own improvement history](../benchmarks/recall/README.md#replay-a-search) · [Understand the math](math.md#what-changes-when-we-can-go-back)

## What happened with our own tests?

We also tried ten schedules using timings from this project's actual tests. The best training result saved only 0.26% at the median in a two-worker model. Our target was 3%. Even with one miss allowed, no leader qualified. The search used all ten trials and kept the original schedule.

Run `python3 -m benchmarks.replay_exploration` to [replay the measurements](../benchmarks/verification/README.md#when-ten-alternatives-fell-short). The 54 test runs were real. The split across workers was modeled. This comparison cannot establish a live build speedup.

## What the experiment taught us

Decision — keep the current scheduler as the default. A fitted correction merits a shadow test where earlier duration estimates consistently omit startup. Check whether the measurement process or runners have changed first. In the simulated abrupt-change case, yesterday’s good correction made the next window 5.08% slower at the median.

This is a reproducible offline experiment on one CI scheduling problem. Each trial executed a distinct scheduling policy on 40 generated build schedules. The evaluator replayed observed durations from the fixtures. No actual CI jobs, model calls, team measurements or production deployments were involved.

```bash
python3 tools/iterate.py demo
python3 -m unittest tests.test_iterate
```

The demo creates a new local report directory. The checked-in artifacts preserve the original version 1 simulation. Version 2 ignores worker renaming when counting distinct options and records the stopping rule. The commitments change. The default example reproduces all 40 assignments, scores and decisions.

## Experiment 1 — improve a working baseline

The [first scheduling benchmark](experiments.md) had selected `refine`, which balances the longest jobs first and tries pair exchanges. The new experiment asks what happens when the estimates omit a per-check startup cost. It compares every trial with refine, including all checks on the same workers.

![Four improvements across forty training trials](../examples/iterations/trajectory.png)

[Interactive report for local viewing](../examples/iterations/report.html) · [Inspect all 40 critiques](../examples/iterations/ci/rounds.csv) · [Vector chart](../examples/iterations/trajectory.svg) · [Frozen policy and scores](../examples/iterations/ci/lock.json) · [Final measurements](../examples/iterations/ci/results.json)

The first proposal adds the observed median estimation error. It delivers a 6.54% median reduction but slows one build by 10.12%, so the evaluator discards it. Each subsequent round estimates the utility of untried proposals from up to three nearby observed policies. Distance rewards exploration in rounds 1–15, then receives less weight. Scores reward median and aggregate improvement and penalize tail regressions. Proposals vary startup cost, adjustment for unusually long tests and the assignment algorithm. The `moves` variant can move a single check between workers after pair exchanges. Identical assignments are skipped without counting as trials.

A retained policy must save at least 3% of modeled time at the median across paired builds, lower total time, avoid a higher p90, avoid any slowdown over 10%, and improve on the best qualifying median. Lower total elapsed time breaks ties. The 3% target reflects an incremental change to a previously optimized baseline. It differs from the original benchmark’s 10% default.

| Round | Training median reduction | What changed |
| --- | ---: | --- |
| 4 | 4.63% | Longest first, 2,014 ms extra per check and a smaller weight on long checks |
| 15 | 4.97% | Single moves, 3,626 ms extra and a larger weight on long checks |
| 16 | 6.54% | Pair exchanges, 4,431 ms extra and no long-check adjustment |
| 18 | 6.78% | Pair exchanges, 3,626 ms extra and no long-check adjustment |

Four proposals became incumbents. Thirteen others passed the gates but did not improve on the incumbent. Twenty-three failed a gate. The final 22 attempts left round 18 in place.

### Why 15 of 40 appears here

For 40 distinct ranks in random order, skipping the first r then accepting the next record has success probability `(r / 40) × sum(1 / k for k = r…39)`. The maximum occurs at r = 15.

Here, feedback determines which policy comes next, and prior proposals can be recalled. The classical guarantee does not apply. A counterfactual stopping after the first qualifying record beyond round 15 would have chosen round 16. Continuing with recall found round 18. Only round 18 went to final evaluation.

### What survived a fresh window

The initial SHA-256 commitment covered the selected policy, trial history, acceptance rules, evaluator source fingerprint and evaluation seed before the final window was generated. The synthetic generator varies workers, check sizes, timing noise and a 2.5–5.5 s startup charge missing from estimates.

| Evaluation | Median reduction | Interpretation |
| --- | ---: | --- |
| 40 fresh builds with missing startup | +8.07% | All 40 improved. p90 fell from 76.005 to 71.147 s. |
| Omit one build at a time | +7.92% to +8.23% | Every 39-build subset still passed. |
| Replace estimates with actual durations | −5.08% | The correction double-counts startup. Reject. |
| Add independent timing jitter of up to 40% | +5.52% | The worst build slowed by 11.06%. Reject. |

Try the [six-test puzzle](math.md#which-machine-finishes-last) and the [sensitivity analysis](math.md#why-did-the-same-change-make-builds-slower). Check whether the timer includes startup, then inspect the biggest slowdown. The median gain and the worst result answer different questions.

The last three checks diagnose fragility. They reuse the first final window. They provide no independent replications. The recorded median intervals use the [lab’s sign-based calculation](lab.md), subject to the same assumptions.

## Experiment 2 — decide when to apply the correction

A separate decision rule used the first experiment’s weaknesses to define a new test. It kept the fitted function unchanged. Each scenario used 40 new calibration builds to decide before generating 40 more evaluation builds. The recorded build fingerprints are disjoint across windows.

Apply the fitted policy only if there are at least 20 prior builds and all four conditions hold. At least 80% of check durations exceed their estimates. The median error is between 50% and 150% of the fitted startup. The p90 absolute deviation from that median stays within 60% of the startup. The medians of per-build error summaries in the two halves differ by at most 40% of the startup. Otherwise retain refine. These thresholds are trial settings. Reassess them on a separate dataset before applying elsewhere.

| Fresh condition | Always apply the correction | Prior-window decision | Outcome |
| --- | ---: | ---: | --- |
| Persistent startup omission | +6.86% | +6.86% | 37 of 40 wins. Discuss a shadow test. |
| Estimates already accurate | −4.49% | 0% | Kept refine. |
| Noisy measurements | +2.78% | 0% | Kept refine. Avoided a 14.14% worst-case slowdown. |
| Estimates suddenly corrected | −5.08% | −5.08% | Rejected. The worst build slowed by 20.69%. |

[Calibration decisions](../examples/iterations/ci/calibration/gate.json) · [Second evaluation](../examples/iterations/ci/calibration/gate-results.json)

Operational consequence. History alone cannot detect a new timing convention. The separate preview command uses refine if the operator indicates changed or unknown conditions, or if the recorded evaluation failed. This check was added after the experiment. The table preserves the original loss. Remeasure after a runner, instrumentation, cache or workload change. Run the first live comparison in parallel with existing CI, preserving the usual review and rollback path.

## Reproduce with private CI data

Use four chronological, disjoint files in the [same JSON format](experiments.md). Each accepts 8–40 builds, but provide at least 20 calibration builds. Use independent checks on equivalent workers. The tool recomputes the reference assignment with refine, overriding the supplied baseline for this comparison. Keep the local inputs and reports private.

```bash
python3 tools/iterate.py train reports/private-trial --data reports/train.json
# Copy the printed training commitment into LOCK.
LOCK='replace-with-training-commitment'
python3 tools/iterate.py validate reports/private-trial "$LOCK" --data reports/first-eval.json
python3 tools/iterate.py calibrate reports/private-trial "$LOCK" reports/private-trial/calibration \
  --prior reports/first-eval.json --data reports/calibration.json
# Copy the printed calibration commitment into GATE.
GATE='replace-with-calibration-commitment'
python3 tools/iterate.py validate-gate reports/private-trial/calibration "$GATE" --data reports/second-eval.json
python3 tools/iterate.py plan reports/private-trial/calibration "$GATE" reports/next.json --context unchanged
```

Use `--context unchanged` only after verifying that the estimator, workload and runners still match. Omitting the flag defaults to unknown. The preview prints an assignment and never updates CI. Keep the commitments outside the report folder. They detect changes relative to a known digest, without authenticating the person who supplied that digest. Each final command refuses an existing output. Avoid repeated tuning against the same evaluation window. Set the budget and stopping rule on `train` only. The default is 40 distinct trials. If the data cannot produce enough different assignments, the runner stops without recording a winner.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
