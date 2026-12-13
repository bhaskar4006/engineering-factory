# Optional schedules

No jobs are installed. Prefer events for checks on changed code. Use a timer only to surface waiting work or run an agreed measurement. Start manually, time it, check the recipients and remove any job that produces no decision for two cycles.

| Suggested UTC cron | Work | Consumer and response |
|---|---|---|
| `17 9,14 * * 1-5` | Refresh the [private queue](dashboard.md) at two staffed review windows | Duty reviewer takes the oldest actionable item. Adjust to local staffed hours and daylight saving. Ignore overnight age as an individual signal. |
| `23 2 * * 2-6` | Run a known-good and known-bad synthetic check on a clean pinned runner | Harness owner pauses intake if a bad change passes or a good one fails. Run after policy changes too. |
| `37 8 * * 1` | Analyze the prior complete window of serial CI traces using [the lab](lab.md) | Build owner inspects the holdout, cost and confounders. Keep the current order until a person confirms a prospective trial. |
| `41 9 * * 5` | Refresh a title-free queue for the weekly operating review | Lead records one decision and a follow-up date. Skip when the morning snapshot suffices. |
| `13 10 1 * *` | Review workflow owners, scopes, image pins, retention and spend | Platform owner retires unused workflows. This is a human review reminder. |

**Start with the first row only.** For example, a read-only command on an approved private runner follows.

```sh
umask 077
mkdir -p reports
python3 dashboard.py --repo 'A=example/service-a' --repo 'B=example/service-b' \
  --hide-titles --output reports/queue.html
```

Use a read-only identity, a private output location, a fixed working directory, one run at a time, a timeout and an owner for failed or stale snapshots. Never publish the report to the public repo. Check even title-free data for sensitive metadata. Use a separate disposable runner without GitHub credentials for synthetic checks. Run `python3 -m unittest test_factory.Harness.test_wrong_but_plausible` and `python3 factory.py demo --docker` for the second row.

For the third row, supply a **fresh** complete, ordered trace CSV under the lab schema. Run `python3 lab.py order reports/checks.csv --json`. Read the decision field. A successful exit only confirms that the analysis ran. Keep the team trial on its agreed end date after outcomes mature. Repeatedly checking for a favorable result makes the comparison less reliable.

Do not schedule label approval, model submissions, merges, deployments, performance scoring or changes to team membership. Record the owner, expiration date, monthly budget, alert route and disable procedure before enabling a job.
