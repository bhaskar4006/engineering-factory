# Run the review handoff

A growing review queue can hide two very different delays. A change may need a reader, or two teams may still disagree about the design. A second reviewer can help with the first. The second needs a decision from the right owner.

At the start of each staffed window, the duty reviewer takes the oldest overdue pull request. The lead identifies a decision that would unblock delivery. An author who has addressed feedback requests a new review. Treat the board as a snapshot for allocating attention.

## Five-minute rehearsal

Download [the synthetic snapshot](../examples/dashboard/demo.html) and open it locally. Or generate the same file offline with Python 3.11 or later.

```sh
mkdir -p reports
python3 tools/dashboard.py --demo --output reports/queue.html
```

The demo has two teams, four repositories, eleven pull requests and two blocked issues. No accounts or services are involved.

1. Start with Needs action. Six items need attention. Team A has the oldest outstanding review, checkout #91.
2. Select Team B. Two overdue reviews and a blocked issue remain. A reviewer can pick up ledger #77 while the lead checks who can decide the refund policy in #78.
3. Switch to All items to find drafts and approvals. Ask which draft needs a design decision before assigning another build.
4. Explain what changes in this meeting. A good answer includes a decision owner, a next step, and a check-in time. Raw counts alone tell you little about engineering effectiveness.

The filters affect the worklist only. Cards and bars retain the complete team context. With JavaScript disabled the page shows all items. Synthetic entries have no links.

## Count only scheduled review hours

If a queue crosses nights, holidays or time zones, a four-hour wait can expire before anyone is scheduled. Run the same offline example with a [team calendar](../examples/dashboard/calendar.json).

```sh
python3 tools/dashboard.py --demo --calendar examples/dashboard/calendar.json --output reports/shift-queue.html
```

Only ledger #77 reaches four scheduled hours, exactly at the cutoff. It has waited 6h 06m overall. Checkout #91 has waited 8h 47m overall and zero scheduled minutes. Four items need action across both teams. If those long waits matter to customers, revisit coverage with the team. A schedule says when help was planned. It cannot tell you who was actually available.

To use the option with real repositories, put a copy in a restricted directory outside Git. Set `synthetic` to `false`, replace the example dates, time zones and team names, and pass `--calendar /path/to/calendar.json` with the normal `--repo` options. Keep it at team level. No individual attendance records are needed.

- Set `from` and `through` to inclusive local dates covering the capture and every pending review start. The range can cover up to 732 days. Include all selected teams, at most 32 in one file.
- Choose an IANA `zone` for each team. The option needs the system time-zone database. Monday is 1 and Sunday is 7 in `weekdays`. Each of up to eight daily `shifts` has an inclusive start and exclusive end. Use sorted local 24-hour intervals and split overnight shifts at midnight. Use `24:00` only for an end.
- A date in `overrides` replaces the whole day. Use `[]` for a closure or list the hours to add weekend coverage. The calculation counts actual elapsed seconds inside the shifts. If a shift boundary is skipped or repeated at a clock change, supply a date override with unambiguous endpoints.
- A stale range, missing team, unavailable time zone or invalid file stops the refresh and preserves the previous report. Check the capture time. Omit the flag to use ordinary elapsed time.
- The schedule changes the review threshold and ordering only. Every pending item still shows elapsed time. Blockers, changes requested, drafts and approvals keep their own clocks. The HTML contains the resulting waits and timestamps. It omits the shift definitions and zone names.

## Use your repositories

Install [GitHub CLI](https://cli.github.com/) and use an approved identity with read access to repository metadata, pull requests and issues on GitHub.com. Check `gh auth status`. The script uses [read-only GraphQL queries through gh api](https://cli.github.com/manual/gh_api). It has no write or messaging operation.

Replace the example names below. Run from the factory root.

```sh
mkdir -p reports
python3 tools/dashboard.py \
  --repo 'Team A=example/checkout' --repo 'Team A=example/catalog' \
  --repo 'Team B=example/ledger' --repo 'Team B=example/sync' \
  --review-hours 4 --hide-titles --output reports/live-queue.html
```

- Repeat `--repo 'TEAM=OWNER/REPO'` for every repository. Each repository belongs to one display group. For a shared monorepo, use a group such as `Shared`. Grouping follows the supplied mapping, independent of issue metadata.
- Omit `--hide-titles` to see item titles in the HTML. With this option GitHub skips the title field. Team names, repositories, numbers, timestamps and links remain visible. The queries request no assignee, author, reviewer, comment or issue body.
- The default issue labels are `blocked` and `status:blocked`. To include a separate hold queue, pass `--blocked-label blocked --blocked-label status:blocked --blocked-label factory:hold`. Any explicit label list replaces the defaults. Deduplication uses repository and item number.
- Check the UTC timestamp before acting. Refresh by rerunning the command. A failed query, partial GraphQL response or failed save exits nonzero and leaves the previous snapshot in place. Check the exit status before distributing a refresh. Large repositories can change during pagination.
- Use one writer per output file. A refresh may hide titles. To restore them, change repository assignments, change the set of blocker labels or replace a queue from an older version, choose a new file. If a refresh fails, the old file keeps its original contents. Inspect it before sharing. These checks help prevent mistakes in a trusted directory. They cannot enforce access control.
- Store live snapshots in a restricted location. The tool creates owner-only files on POSIX and replaces a previous queue in the same mode atomically. Keep demo and live output paths separate. The local report has no external assets, analytics or automatic network requests. Opening a real item follows a GitHub link. Keep live reports out of commits and public pages.

## Read the clocks correctly

| Queue | Clock and interpretation | Next move |
| --- | --- | --- |
| Within target / overdue | Count elapsed hours (or scheduled hours with `--calendar`) from the latest ready-for-review event or explicit review request. Fall back to creation. The default threshold is four hours inclusive. | Check the oldest work first during staffed hours. No off-hours pages. |
| Blocked issues | Time since the last GitHub issue update. A label change or a comment can reset the clock. | Confirm the actual dependency and when it began. |
| Needs changes | Time since the most recent recorded approval or changes request when GitHub's aggregate state requests changes. | Have the author address feedback and explicitly request another review. |
| Draft / approved | Draft age starts at PR creation. Approved age starts at the latest recorded decision. | Confirm readiness or check CI, branch protections and staging evidence in GitHub. |

An approval or changes request at or after the latest clock start can end a review wait. GitHub's aggregate [review decision](https://docs.github.com/en/graphql/reference/pulls#enum-pullrequestreviewdecision) takes precedence. When it is null, the latest approval or changes request is a fallback. An additional pending approval can keep a PR in the queue. A comment alone does not resolve it. A newer explicit request restarts the clock. A push alone does not.

This is a triage heuristic. API-visible decisions can include bots. Draft history, dismissed reviews, request cancellations, approvals that predate new commits and repository rules can make the displayed queue differ from the current review need. Check the PR before taking action. The snapshot cannot authorize a merge or verify independent reviewers. It does not measure staffed time to first substantive feedback, historical throughput or individual performance.

For an experiment, separately capture staffed minutes to first substantive feedback and rework after review. Compare similar work in the same service over time. Check whether review interruptions or defects increased before expanding the rotation.

## Verification

```sh
python3 -m unittest -v tests.test_dashboard tests.test_review_calendar
```

The tests use local fixtures and simulated API responses. They check fresh review cycles, target boundaries, pagination, overlapping labels, escaped content, failed refreshes, read-only queries and title suppression.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
