# Experiment lab

Start with a decision. **Would moving a cheap check earlier surface mistakes sooner? Would rotating reviewers reduce waiting without making their week worse?** The lab evaluates these two questions locally with the Python standard library. It runs once and exits. It never edits CI, assigns people, merges a change, or calls a model.

```bash
python3 lab.py demo
python3 lab.py order examples/lab/checks.csv
python3 lab.py team examples/lab/pilot.csv --json
python3 -m unittest test_lab
```

The bundled CSVs are **synthetic**. In the pilot example, both teams cut typical review waits by about 28% on matched days. A earns a discussion. B triggers a stop because more changes needed rework and reviewer effort grew 20%. These examples teach the decision rule. They say nothing about your teams’ performance.

## 1. Run a small automatic experiment

```bash
mkdir -p reports
python3 lab.py measure > reports/archive-checks.csv
python3 lab.py order reports/archive-checks.csv
python3 lab.py order reports/archive-checks.csv --json > reports/order.json
```

`measure` creates 60 ZIP release fixtures in memory and times three real checks against each. Every second fixture has an incorrect release tag, every fifth has a bad schema, and every seventeenth has a truncated payload. All 180 checks run. Durations vary with CPU load. The injected fault frequencies make this a test of the method.

For a useful decision, export your **independent serial checks** in [this format](../examples/lab/checks.csv). One row records one completed check. Keep the same checks in baseline order for every build, including failed builds. Use increasing integer build IDs, simple check labels, positive elapsed seconds and `pass` or `fail`. Define a representative time window in advance. Use complete traces, including green builds. A fail-fast pipeline needs a temporary observation window that continues through every check. Never infer an unrun result.

The experiment has a fixed budget of three orderings.

1. Train on the earliest 60% of builds, rounded down. Compare the current order, shortest mean duration first and highest smoothed failure frequency per second first. The latter ranks by `(failures + 1) / mean_seconds` because every check has the same observation count.
2. Pick the order with the lowest summed time to first failure on failed builds in training. Retain the current order on a tie. Freeze the choice.
3. Replay the chosen order on the latest 40% exactly once. Record the paired reduction, mean and p90 time to first failure. At least ten failed builds must appear in each partition. A worse or unchanged mean blocks a recommendation.

The model changes the order only. Green builds take the same total time under replay. It assumes runtimes and outcomes are independent of order. Parallel jobs, caches, setup dependencies, state reuse, flakes, authorization gates and ordered release checks can break that assumption. Keep those outside this experiment. Never reorder a required sequence such as first reproducing a defect, then verifying a fix. If the result merits discussion, try the order in a separate local lane, run every required gate and measure the actual impact on a **new** window. Repeatedly tuning against the same holdout overstates the evidence.

## 2. Try one change per team

Example hypothesis — “For small routine changes, one rotating primary reviewer and a backup will reduce working minutes to first substantive review by at least 20% without increasing rework or excessive reviewer load.”

Agree the eligible change class, working calendar, review definition, follow-up period, measurement dates, owner and rollback before starting. Discuss the rotation with the team. Use two working weeks of baseline and two of pilot per team as a starting point. Stagger the pilots if both teams share reviewers. Keep safety rules, routing for specialist reviews and staffing stable. Avoid another process change during the window. Collect confidential qualitative feedback separately. A person can call a stop even if every number looks good.

Copy the [pilot schema](../examples/lab/pilot.csv) into an approved local location. Use one aggregate row per team and eligible workday. Keep a calendar of excluded dates with reasons. Use the same inclusion rules in both periods.

| Column | Definition |
| --- | --- |
| `team`, `phase`, `date` | Pseudonym such as A, `baseline` or `pilot`, and local YYYY-MM-DD when review was requested. |
| `eligible`, `reviewed` | Count all changes entering the queue that day. Count those receiving substantive human feedback by the agreed follow-up cutoff. Keep waiting work visible. |
| `median_minutes` | Daily median working minutes until first meaningful human feedback among those reviewed. Exclude bot acknowledgments. Use positive fractional minutes for sub-minute reviews. Leave blank only for zero reviews. |
| `rework`, `escalations` | Counts of distinct eligible changes needing avoidable correction or escalation within a fixed window, such as seven days after request. A change counts at most once in each category. |
| `load_minutes` | Total active reviewer effort for that cohort, including backup and follow-up work. Use a consistent estimate. Enter 0 only for zero reviews. |
| `stop` | Set to 1 on a pilot day for an incident, team objection or other immediate halt. Otherwise use 0. Act immediately, even before the report. |

Run `python3 lab.py team reports/pilot.csv` after the final cohort matures. The tool compares each team with its own history. It matches first Monday to first Monday, second Monday to second Monday and so on. It requires all pilot dates after baseline, identical weekday counts, all reviews observed, at least ten matched days and at least twenty eligible reviews in each window. Incomplete follow-up prompts investigation. Never drop slow cases to pass the gate. If the data include holidays, releases, on-call spikes or different change sizes, investigate before drawing conclusions.

## Interpret the decision

| Result | Action |
| --- | --- |
| STOP | Pause or reverse the pilot. Inspect the guardrail, even if speed improved. For a replay, leave the current order intact. |
| HOLD | Data are incomplete or too sparse. Investigate missing observations and agree on a new complete window. |
| KEEP | Retain the current practice. Retire this hypothesis or change one assumption and collect fresh data. |
| DISCUSS | Ask the people doing the work whether to repeat the trial or expand one step. Document dissent, the accountable owner and the reversal condition. |

A pilot stop signal wins immediately. With adequate samples, any rise in rework or escalation **rate** blocks adoption. More than 10% growth in total effort, effort per review or p90 also stops the trial. For the team experiment p90 describes daily medians and can hide a single severely delayed review. Inspect long waits separately. These are adjustable pilot guardrails chosen here, with no claim of industry-wide validity.

Each pair contributes `100 × (before − after) / before`. Take the median across pairs. This can differ from comparing the two displayed medians. A discussion requires at least 20% median improvement and a positive lower endpoint for the displayed interval. The interval uses binomial order statistics for the median, with nominal coverage of at least 95% for independent, identically distributed continuous differences. At ten observations it spans the second to ninth sorted values. Serial correlation, weekday effects, team learning, changed workload and repeated looks can invalidate that interpretation. Treat the output as a screening rule. It cannot establish causality.

## Keep the evidence

Use UTF-8 CSVs under 16 MiB and up to 100,000 rows. Keep real logs and reports in approved access-controlled storage. The repository ignores `reports/`, but a Git ignore rule provides no confidentiality. Exclude employee names, message bodies and customer content. Suppress small groups in shared reports. Use aggregated workflow results solely for process learning.

Append `--json` to `demo`, `order` or `team` for structured output with dataset SHA-256. A successful analysis exits 0 even on STOP. Invalid CSV exits 2. Store the following record beside the output.

```text
Question and single change
Responsible owner and team consent
Windows, sampling rules, follow-up cutoff
Success threshold and immediate stop conditions
Source digest, lab revision, decision and exceptions
Qualitative feedback and confounders
Adopt, reverse or repeat with one change
Date for the next review and rollback owner
```

The design borrows the propose, run and evaluate cycle from [AutoRA](https://github.com/AutoResearch/autora). A finite policy comparison keeps costs and candidate choices visible. [Zhou, Valentine and Bernstein’s DreamTeam study](https://hci.stanford.edu/publications/2018/dreamteam/zhou_sharon_dreamteam.pdf) explored timing constraints on team changes in a short study of three-person teams. The practical adaptation here is to limit simultaneous changes, learn within each team and preserve team judgment. This tool implements neither AutoRA’s model discovery library nor DreamTeam’s bandit algorithm.
