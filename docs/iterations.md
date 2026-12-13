# Forty scheduling trials and a second decision rule

**Decision — keep the current scheduler as the default.** A fitted correction merits a shadow test where earlier duration estimates consistently omit startup. Check whether the measurement process or runners have changed first. In the simulated abrupt-change case, yesterday’s good correction made the next window 5.08% slower at the median.

This is a reproducible offline experiment on one CI scheduling problem. Each trial executed a distinct scheduling policy on 40 generated build schedules. The evaluator replayed observed durations from the fixtures. No actual CI jobs, model calls, team measurements or production deployments were involved.

```bash
python3 iterate.py demo
python3 -m unittest test_iterate
```

The demo creates a new local report directory. The checked-in artifacts contain synthetic data only.

## Experiment 1 — improve a working baseline

The [first scheduling benchmark](experiments.md) had selected `refine`, which balances the longest jobs first and tries pair exchanges. The new experiment asks what happens when the estimates omit a per-check startup cost. It compares **every trial with refine**, including all checks on the same workers.

![Four improvements across forty training trials](../examples/iterations/trajectory.png)

[Interactive report for local viewing](../examples/iterations/report.html) · [Inspect all 40 critiques](../examples/iterations/ci/rounds.csv) · [Vector chart](../examples/iterations/trajectory.svg) · [Frozen policy and scores](../examples/iterations/ci/lock.json) · [Final measurements](../examples/iterations/ci/results.json)

The first proposal adds the observed median estimation error. It delivers a 6.54% median reduction but slows one build by 10.12%, so the evaluator discards it. Each subsequent round estimates the utility of untried proposals from up to three nearby observed policies. Distance rewards exploration in rounds 1–15, then receives less weight. Scores reward median and aggregate improvement and penalize tail regressions. Proposals vary startup cost, adjustment for unusually long tests and the assignment algorithm. The `moves` variant can move a single check between workers after pair exchanges. Identical assignments are skipped without counting as trials.

A retained policy must cut median modeled time by at least 3%, lower total time, avoid a higher p90, avoid any slowdown over 10%, and improve on the best qualifying median. Lower total elapsed time breaks ties. The 3% target reflects an incremental change to a previously optimized baseline. It differs from the original benchmark’s 10% default.

| Round | Training median reduction | What changed |
| --- | ---: | --- |
| 4 | 4.63% | Longest first, 2,014 ms extra per check and a smaller weight on long checks |
| 15 | 4.97% | Single moves, 3,626 ms extra and a larger weight on long checks |
| 16 | 6.54% | Pair exchanges, 4,431 ms extra and no long-check adjustment |
| 18 | 6.78% | Pair exchanges, 3,626 ms extra and no long-check adjustment |

Four proposals became incumbents. Thirteen others passed the gates but did not improve on the incumbent. Twenty-three failed a gate. The final 22 attempts left round 18 in place.

### Why 15 of 40 appears here

In the classical secretary problem, candidates arrive in random order, past decisions are irreversible and the objective is to identify the single best candidate. With 40 distinct ranks, skipping the first r then accepting the next record has success probability `(r / 40) × sum(1 / k for k = r…39)`. The maximum occurs at r = 15. The familiar 37% is an approximate **observation fraction**. It does not prescribe a number of iterations.

Here, feedback determines which policy comes next, and prior proposals can be recalled. The classical guarantee does not apply. A counterfactual stopping after the first qualifying record beyond round 15 would have chosen round 16. Continuing with recall found round 18. Only round 18 went to final evaluation.

### What survived a fresh window

The initial SHA-256 commitment covered the selected policy, trial history, acceptance rules, evaluator source fingerprint and evaluation seed before the final window was generated. The synthetic generator varies workers, check sizes, timing noise and a 2.5–5.5 s startup charge missing from estimates.

| Evaluation | Median reduction | Interpretation |
| --- | ---: | --- |
| 40 fresh builds with missing startup | +8.07% | All 40 improved. p90 fell from 76.005 to 71.147 s. |
| Omit one build at a time | +7.92% to +8.23% | Every 39-build subset still passed. |
| Replace estimates with actual durations | −5.08% | The correction double-counts startup. Reject. |
| Add independent timing jitter of up to 40% | +5.52% | The worst build slowed by 11.06%. Reject. |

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

**Operational consequence.** History alone cannot detect a new timing convention. The separate preview command uses refine if the operator indicates changed or unknown conditions, or if the recorded evaluation failed. This check was added after the experiment. The table preserves the original loss. Remeasure after a runner, instrumentation, cache or workload change. Run the first live comparison in parallel with existing CI, preserving the usual review and rollback path.

## Reproduce with private CI data

Use four chronological, disjoint files in the [same JSON format](experiments.md). Each accepts 8–40 builds, but provide at least 20 calibration builds. Use independent checks on equivalent workers. The tool recomputes the reference assignment with refine, overriding the supplied baseline for this comparison. Keep the local inputs and reports private.

```bash
python3 iterate.py train reports/trial --data reports/train.json
# Copy the printed training commitment into LOCK.
LOCK='replace-with-training-commitment'
python3 iterate.py validate reports/trial "$LOCK" --data reports/first-eval.json
python3 iterate.py calibrate reports/trial "$LOCK" reports/trial/calibration \
  --prior reports/first-eval.json --data reports/calibration.json
# Copy the printed calibration commitment into GATE.
GATE='replace-with-calibration-commitment'
python3 iterate.py validate-gate reports/trial/calibration "$GATE" --data reports/second-eval.json
python3 iterate.py plan reports/trial/calibration "$GATE" reports/next.json --context unchanged
```

Use `--context unchanged` only after verifying that the estimator, workload and runners still match. Omitting the flag defaults to unknown. The preview prints an assignment and never updates CI. Keep the commitments outside the report folder. They detect changes relative to a known digest, without authenticating the person who supplied that digest. Each final command refuses an existing output. Avoid repeated tuning against the same evaluation window. If the training data yield fewer than 40 different assignments, the runner stops instead of padding the record.
