# Did the winning idea really help?

[All guides](README.md) · [First lesson](tutorial.md) · [Research](ai-research.md) · [Evidence behind the rule](../benchmarks/evolution/README.md)

The fastest run of the morning could be a better design. It could also be the only run that had the machine to itself. Let the search nominate one idea. Give that idea a fair comparison on fresh work.

Use this optional check for a noisy, positive measure such as latency, cost per request or throughput. For a clear bug, a regression test may be all you need.

## Try the two commands

From the Factory checkout, preview the [example plan](../examples/lab/plan.json) before looking at any results.

```sh
python3 tools/confirm.py examples/lab/plan.json
```

The goal is a typical latency improvement above 3%. No case may get more than 10% slower. The plan has room for 16 independent workloads. The preview says 12 must beat the target. Write down the plan hash with the versions being compared.

Now give the tool the [synthetic measurements](../examples/lab/pairs.csv).

```sh
python3 tools/confirm.py examples/lab/plan.json examples/lab/pairs.csv
```

The example returns `DISCUSS`. Twelve workloads beat the target, one meets it exactly and three get slower. The median improvement is 4.83%. The worst slowdown is 2.63%. Every required check passed. The team still decides whether the sample represents its users.

## Use it in your project

1. Ask `factory-goal` or `factory-research` to plan the comparison. In Codex use `$factory-research`. In Claude Code or Kiro use `/factory-research`. The request below is planning only.

   > Plan ways to lower response time without changing results. Budget 10 options. Stop after 3 misses. Track cost, result and worst case. Reserve fresh workloads for one finalist.

2. Compare proposals on the same development cases. Include the current version and a simple alternative. A cheap correctness check can rule out a candidate before expensive timing. Keep a short record for each idea. Charge retries to the cost budget. Choose one finalist and stop editing it.
3. Copy the example plan. Set a metric with units, two distinct version labels, `lower` or `higher`, a gain worth adopting, a maximum acceptable loss and a pair count. Set these before seeing fresh results. The tool supports 5–256 pairs. Pick a count based on expected variability, the gain worth detecting and available effort. Sixteen is an example.
4. Choose representative cases the search has never seen. Run both versions on the same input under comparable conditions. Randomize which goes first. If several timings share a job, machine incident or workload, summarize them into one independent unit using a method chosen in advance. A new row name cannot make repeated timings independent.
5. Supply one row per case. Keep version labels in the header, the metric in every row and the local check outcome in `checks`. Use `pass` only when every required check for that case passed. A missing or invalid result blocks a claim. Never discard a failed case. Stop a broken trial and preserve its failure even if there is no timing.

```csv
case,metric,current,idea-06,checks
workload-01,latency-ms,100,93,pass
workload-02,latency-ms,120,112,pass
```

Use short pseudonymous labels, positive measurements between `1e-9` and `1e9`, and percentages from 0 to 100. The plan and CSV must describe the same comparison. Run the commands above with your paths. Add `--json` for both input hashes, the decision, worst case and counts. Save the original plan hash separately and compare it with the result. The tool reads local files. It cannot verify freshness, independence, what ran or whether the plan was changed.

## Read the result

| Result | Next step |
|---|---|
| `HOLD` | Finish the planned batch. Even 12 early wins must wait for all 16 pairs. |
| `KEEP` | Retain the baseline. You may stop optional measurements once success is impossible. Five misses leave at most 11 wins out of 16. |
| `STOP` | A required check failed or a loss exceeded the agreed limit. Investigate the specific case. |
| `DISCUSS` | The complete batch cleared the rule. Check representativeness, cost, tail risk and project policy with the owner. |

The fifth miss ends a losing confirmation attempt even if the misses are spread apart. The earlier search rule counts consecutive misses and resets when a new leader appears. These counters answer different questions. All required tests and release checks still apply.

### A faster median can hide a bad day

Two workers cut the median time in the [Factory’s first timing study](../benchmarks/local-checks.csv) by 25.5%. Yet pair 35 took 46.1% longer. In the [repeat study](../benchmarks/local-checks-repeat.csv) the median gain was 23.9% and pair 5 took 70.7% longer. With the example’s 10% loss limit both return `STOP`. That limit was applied after the fact to illustrate the decision. The 40 pairs in each study repeat four scenarios and cannot establish how often a regression will occur in your project.

The [math lesson](math.md#why-wait-for-the-whole-batch) explains the one-sided exact binomial test. It measures how consistently the change beats the target. Use a separate check if your main concern is total spend, mean latency or a rare severe failure. One failed confirmation keeps the baseline. A revised idea needs a new plan and untouched cases. Repeated attempts to get a passing result need an error budget across attempts.

[Compare the approaches](../benchmarks/evolution/README.md) · [Review by risk](review.md) · [Check the deployed outcome](canary.md)
