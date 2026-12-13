# A private program review

**Start with a decision.** Which outcome needs attention? Which person or pair can resolve the next dependency? Is capacity being spent on an experiment without a sponsor? A chart of activity cannot answer those questions on its own.

## Try the synthetic portfolio

```sh
python3 parallel.py demo --out runs/batch-demo
python3 portfolio.py --demo --batch runs/batch-demo/summary.json --output reports/programs.html
```

Use a new batch folder or reuse its existing summary. The batch is optional. Open the generated HTML locally. No server, network fetch or third-party chart script is needed. The dashboard embeds the data. Filters only change the display. Never share the file with someone who should not see its complete contents.

1. **Programs** shows target movement in either direction. The example's first-visit metric rose from 68 to 73 toward a goal of 78, closing 50% of the gap. Exports regressed. Open the affected work to see the owner and next decision.
2. **Work** filters by program, team, kind and owner, title or ID. Triage the unaligned cleanup. A passing batch result does not resolve a business dependency. Demo tasks are copies of the same fixture.
3. **Capacity** counts Active, Review and Blocked items against each team limit. Treat it as a reason to help a blocked engineer or free a reviewer. WIP counts do not measure effort, staffing or output.
4. **Value** shows the monthly scenario. Drag benefit realization to zero. The example now loses the entire $1,300 of incremental costs. At the default, net expected value is $480. Released capacity is shown separately. The slider never changes the saved data.

## Connect a private register

Keep the register in a trusted, access-controlled location. Use the [example](../examples/portfolio/plan.json) as a schema and replace every sample row. Never store private inputs in a public fork. Use `--plan /private/path/portfolio.local.json`. Use a separate filtered source to prepare a leadership-only report.

```sh
python3 portfolio.py --plan /private/path/portfolio.local.json --output reports/programs.html
# Optional read-only lookup and local build overlay
python3 portfolio.py --plan /private/path/portfolio.local.json --github \
  --batch runs/batch-1/summary.json --output reports/programs.html
```

- Set `as_of` to the actual register date. All dates use YYYY-MM-DD. Use one reporting month and currency USD. Teams map to agreed active item limits. Update outcomes with their owners before a review and rebuild the snapshot. File age matters. There is no background refresh.
- Every program has a stable lowercase ID, name, sponsor, user goal, metric, numeric baseline, current result, distinct target, due date, next decision and nullable value. Use the same units and denominator. Progress equals (current − baseline) / (target − baseline). Percentages can exceed 100 or be negative.
- Each work item has a unique ID, program ID or null for unaligned work, team, accountable owner or pair alias, Feature or Research, title, status, due and updated dates, dependency IDs, evidence URL or empty string, and next action. Status is Planned, Active, Review, Blocked or Done. Dependencies must form a directed acyclic graph. Reserve `none` for filters. For owners, use only the minimum necessary identifying data. Never rank people using the queue.
- Add `--github` to refresh [GitHub evidence](signals.md) for supplied issue and PR links. The command leaves program metrics, owners, timestamps and status under human control. Evidence can be newer than the reporting date. A failed lookup stops rendering and leaves the last file unchanged. Check timestamps before acting.
- Repeat `--batch` with distinct [parallel](parallel.md) summaries. The batch task ID must match the register item. For a live import its `evidence` must point to the exact GitHub issue. Use either the current issue with a batch or a PR link for review signals. Keep only the latest summary per item. No model submission, merge or issue write occurs.

## Health rules

**Act** on a blocker, failed imported build, failed GitHub checks, open dependency on started work, movement away from target, or overdue unmet target. **Watch** covers other exceptions, including overdue work, a five-calendar-day stale active item, WIP over limit, missing completion evidence, requested changes, a completed item lacking a merged PR or an issue closed as completed, or an outcome with no work or only finished work below target. Planned dependencies marked Waiting are informational. **Clear** means none of these conditions fired. These rules cannot certify overall service health or predict delivery dates.

## Reconcile dollars

Use `value: null` when the economics are unknown. Reports show how many programs are priced. Do not enter zeros for missing observations.

| Field | Monthly meaning |
|---|---|
| baseline_hours, actual_hours | Comparable active staff hours for the same volume and quality. Include review, repair, research, support and monitoring. |
| rate | Approved loaded USD per hour. Capacity valuation only. |
| margin | Incremental contribution margin before the new factory costs. Exclude unrelated revenue. |
| avoided_spend | Cash expense actually avoidable outside the labor capacity calculation. |
| cost | Incremental model, runner, supplier and operational cost, with any setup allocation stated once. Reconcile [model usage](cost.md) with invoices. |
| confidence | Analyst assumption between zero and one for the benefit realization estimate. It is not statistical confidence. |

Expected financial impact = (incremental margin + avoided spend) × confidence − cost. Capacity = (baseline hours − actual hours) × rate. Never add capacity to cash savings automatically. Assign each benefit to one program only. Reconcile the close with finance and track quality and incidents alongside money. The tool checks arithmetic and structure. It cannot infer causality, eliminate overlap between business claims or confirm realized savings.
