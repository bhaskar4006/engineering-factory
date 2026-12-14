# A manual retrospective for recurring friction

Imagine a change sitting in review for a week because nobody knows what a retry should do. Rewriting the review checklist might miss the lesson. An earlier example of the expected behavior might have prevented the delay.

At the end of the month, choose one recurring problem and test a small change. If the evidence is thin, keep the current workflow. This local tool uses only counts you supply. It never reads chat history, scans a repository, starts an agent, runs a command, schedules a job or edits a rule or skill.

```bash
python3 tools/retro.py demo
```

The synthetic example identifies unclear acceptance criteria. It proposes adding a passing example and a counterexample. In a separate simulated comparison, affected cases fall from eight to three across eighteen pairs. Six cases improve, one develops the problem, nine remain unaffected and two still have it. The result is DISCUSS. Investigate the newly affected case before deciding. The demo writes nothing.

## 1. Record a closed period

```bash
mkdir -p reports
python3 tools/retro.py template > reports/observations.local.json
# Fill in counts in your editor before running the next line.
python3 tools/retro.py run reports/observations.local.json
```

Default is the last completed UTC calendar month. For a specified month add `--month 2024-02` to both commands. For an occasional weekly review, use `--week 2020-W53` on both. ISO weeks run Monday through Sunday and can span calendar years. Use a fresh input filename each time. The CLI rejects open and future periods.

Count completed changes in one comparable workflow. For each problem, count affected changes once and the distinct dates on which they occurred. A change can have multiple problems. The template lists five categories. Omit unused categories or leave their counts at zero. See [monthly](../examples/retro/month.json) and [weekly](../examples/retro/week.json) examples.

Use aggregate counts only. Omit identities, paths, messages, prompts, ticket references and free text. The CLI rejects extra fields. Keep reports and inputs private even when the counts are small.

With at least ten changes, a problem qualifies if it affected three or more changes across at least two days. The highest affected count wins, then most days, then category name. A single unusually bad day cannot trigger a proposal.

## 2. Challenge the proposal on new cases

If no changes were affected, including when you pass an untouched template, `run` prints PREVIEW • KEEP. It writes nothing and leaves the period available. You can safely fill in the counts and run again.

Once you report an affected change, the command writes `selection.json` under `reports/retro/PERIOD/`. Set `--out DIR` to choose another private root. A recorded KEEP result ends the review. A PROPOSE result also creates `holdout.template.json` with the selection digest. Copy the template, preserve the digest and fill in the results of an independent manual comparison.

Choose at least twelve previously unused examples before trying the proposed change. Evaluate both approaches on each example with identical acceptance checks. Alternate order or use independent reviewers to reduce learning effects. Change only the proposed step. Stop immediately if quality or safety suffers.

| Field | What to record |
| --- | --- |
| `pairs` | Number of cases assessed both ways |
| `fixed` | Target problem occurred only under the current workflow |
| `introduced` | Target problem occurred only under the trial |
| `both` | Target problem occurred under both workflows |
| `other_regressions` | Cases with any other new regression |
| `baseline_minutes`, `trial_minutes` | Total active minutes for each method, including verification and repair |
| `fresh_cases`, `same_checks` | Set both to true only if verified by a person |

The report and CLI show the total pair count and four mutually exclusive outcomes. Persistent means the problem occurred under both approaches. Unaffected is the remainder after subtracting fixed, introduced and persistent cases. Other regressions can overlap these groups. The tool can check the counts and digest. It cannot verify case independence or human attestations.

```bash
# Complete synthetic rehearsal in a fresh output folder.
python3 tools/retro.py run examples/retro/month.json --month 2024-02 --out reports/rehearsal
python3 tools/retro.py evaluate reports/rehearsal/2024-02/selection.json examples/retro/holdout.json
```

Replace the two paths for a real evaluation. The tool writes `evaluation.json` beside the selection. One selection per period and one evaluation per selection are allowed in the same output directory. Repeats fail without replacing evidence. Keep one directory per workflow and avoid counting the same work in overlapping weekly and monthly reviews.

## 3. Make the decision

Inspect each introduced case, even if the net count fell. Six fixes and three introductions across twelve pairs leave one quarter of the cases newly affected. A single serious harm warrants stopping and restoring the previous workflow, even when the result says DISCUSS. Record any separate regression in `other_regressions`. Keep individual examples out of the aggregate file.

- ROLLBACK if the target problem worsens, another regression occurs, or total active effort grows by more than 10%. End the trial and restore the original step.
- KEEP if fewer than twelve pairs were examined or the improvement falls short of three fewer affected cases and a 25% relative reduction.
- DISCUSS when both improvement thresholds and all guardrails pass. Have a peer inspect the examples, consider confounders and choose whether to pursue a separate reviewed change.

These are practical defaults for a small experiment. They cannot establish causality. Exit code 0 means a result was produced, including KEEP and ROLLBACK. Invalid inputs and repeats return 2. Regular UTF-8 JSON files up to 16 KiB are supported.

To verify the examples, run `python3 -m unittest tests.test_retro`.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
