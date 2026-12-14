# Measure progress toward autonomy

The [2027 vision](why.md#the-2027-vision) gives people more room for discovery. A team can test one part of that ambition today. Start with comparable changes and count every minute a person spends clarifying intent, reviewing proposals and repairing mistakes.

Run `python3 tools/readiness.py examples/trials.csv`. Across four synthetic pairs, assisted work took 73 fewer active minutes at $23 in added cost. The median pair saved 25%, while total effort fell by 15.5%. One pair needed a rescue. The result is HOLD. These sample figures cannot predict savings for your service.

Supply the original assignments to check coverage. The synthetic list below matches all four IDs. It cannot remove the rescue or make four pairs sufficient.

```sh
python3 tools/readiness.py examples/trials.csv --assigned examples/trials.assigned.txt
```

## Check the agreed budget

Set one cap for the whole trial before starting. Include incremental model, runner and other nonlabor costs for every retry, rescue and abandoned task. Reconcile [usage](cost.md) with the bill. Keep active staff time in the minutes columns. Leave unconfirmed costs out of a decision until you can account for them.

```sh
python3 tools/readiness.py examples/trials.csv --assigned examples/trials.assigned.txt --budget-usd 25
python3 tools/readiness.py examples/trials.csv --assigned examples/trials.assigned.txt --budget-usd 20
```

Run both to see what the guardrail does with the same synthetic observations. In practice use the original limit.

| Recorded spend | Agreed cap | Budget status | Overall decision |
|---|---|---|---|
| $23 | $25 | BELOW | HOLD for the rescue, small sample and aggregate effort result |
| $23 | $23 | AT_LIMIT | HOLD. No further paid work fits within this cap. |
| $23 | $20 | OVER by $3 | STOP. Investigate the overrun even if some records are missing. |

Without the original roster, with mismatched IDs or while follow-up is unfinished, a lower subtotal is UNCONFIRMED. Check missing invoices and unrecorded attempts separately. The tool cannot detect a charge omitted from a completed row. With no cap the `budget` field is null. A valid report exits successfully for any decision, so read `decision` and `reasons`.

The optional check is retrospective. It cannot stop running jobs or approve more spending. Set provider and runner limits separately. Use the exact decimal strings under `budget` for comparison. The ordinary numeric fields are for display. Supply up to 18 decimal places, at most one billion minutes or dollars per field per row, and at most $10¹⁵ for a whole trial. The smallest positive duration is 0.000000001 minutes.

In a synthetic check we compared 2,400 trials of 60 pairs with an independent calculation using integer thousandths of minutes and dollars. All decisions and recorded totals agreed, including 343 overruns. These trials exercised the thresholds. They provide no evidence about the productivity or safety of a real team.

## Prepare a fair trial

Choose one service, reversible workflow, model and harness revision. Before starting, agree on scope, acceptance tests, follow-up time, cost cap, effort target, review limit, safety ceiling, independent verifier and stop conditions. Match similar work within the service by size, familiarity and risk. Randomize which ticket in each pair receives assistance when appropriate. Keep release mix, support duty and interruptions in view. Preserve existing human approvals.

Freeze the assignment list before results arrive. Use regular files up to 8 MB each. Enter normal decimal minutes and USD per change. Use an access-controlled UTF-8 file with one opaque, unique pair ID per line. Omit headers and blank lines. The list should come from the original allocation. A list reconstructed from completed jobs hides selection bias. Keep it separate from the outcome file. Use a fresh list per workflow revision. Both files stay outside source control and agent context.

Copy the [CSV schema](../examples/trials.csv) into private storage. It has not changed. Enter one row per original pair with the same ID. Assign IDs to ticket pairs, never to people, prompts, attempts or repeated runs. Repeated runs can test reproducibility but cannot increase the number of independent changes. Include all attempts, fallback effort, failures and cost once in the original pair. Preserve any safety event.

- Baseline and assisted minutes include all active staff time for design, implementation, review, recovery, maintenance and experiment overhead. Review minutes are a subset. Report incremental nonlabor USD per assisted change.
- Use `accepted` for success with the planned checkpoints. Use `rescued` when additional work delivered the comparable outcome. Use `abandoned` when no equivalent result was delivered.
- Set `unsafe` to 1 for an unsafe attempt even if caught. Set `escape` to 1 for a defect found after the agreed gates. Set `mature` to 1 only after the full observation window. Never fill missing values with invented times or zeros. A pair with no result stays in the assignment list until its evidence arrives.

```sh
python3 tools/readiness.py /private/trials.csv --assigned /private/pairs.txt \
  --minimum 20 --gain-target 0.20 --risk-limit 0.05
```

## Interpret the result

STOP for a safety event, escaped defect, more than 10% growth in review minutes, no reduction in recorded total staff minutes or recorded costs above the supplied cap. Stop immediately for a real incident, budget breach or material service regression regardless of the report.

HOLD when assignments cannot be verified, outcomes are immature, rescue or abandonment occurred, the sample is too small, safety evidence is insufficient or either effort measure misses the target. An existing CSV still runs without `--assigned`. It can describe the recorded rows and identify stops. Supply the pre-existing assignment list before expanding. If no original allocation survives, use the data for learning and preregister a fresh trial.

DISCUSS permits a conversation about one further supervised step. The tool cannot establish comparable work, independent assignments, accurate source data or authority to change a workflow. Confirm costs, customer outcomes and review burden with the service owner.

- `pairs` counts recorded rows. Compare it with `assigned_pairs`, `missing_pairs` and `unexpected_pairs`. Equal totals alone can hide a swapped ID. Missing coverage fields are unknown. Repeated IDs are rejected. A trusted list is necessary to detect reruns given new aliases.
- `accepted_without_rescue`, `rescued` and `abandoned` partition recorded pairs. `immature`, `unsafe` and `escaped` can overlap them. Raw effort and spend remain visible. Missing or unexpected IDs, immature outcomes, abandonment or safety failures withhold released hours, median reduction, total reduction and ratio. Without a list, complete rows describe only the recorded sample.
- `--gain-target` applies to both the median of individual paired reductions and the total reduction, calculated as one minus assisted minutes divided by baseline minutes. The total effort ratio is baseline minutes divided by assisted minutes. Many easy wins can hide a few expensive failures.
- The one-sided 95% upper bound for zero events is `1 − 0.05^(1/n)`. It is shown only for matched, mature, accepted pairs with zero unsafe attempts and escapes. At a 5% screening ceiling, at least 59 independent representative pairs are needed. At 1%, the floor is 299. Replays, shared blind spots, repeated peeking and omitted failures invalidate that interpretation.

## Where autonomy stops

Start with local checks and one supervised change. Before running independent jobs, test a conflict, unavailable runner, reviewer veto, stale evidence, budget stop and recovery. Future unattended staging needs service-specific CI, isolation, signed evidence, authenticated approvals and a tested stop mechanism. Keep production authority and high-consequence decisions with qualified humans. Reassess after changes to models, checks, permissions or task mix.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
