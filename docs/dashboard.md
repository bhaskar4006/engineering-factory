# Run the review handoff

At the start of each staffed window, the duty reviewer takes the oldest overdue pull request. The lead identifies one decision that would unblock delivery. The author whose changes are ready requests a new review. This is a point-in-time inventory for allocating attention.

## Five-minute rehearsal

Download [the synthetic snapshot](../examples/dashboard/demo.html) and open it locally. Or generate the same file offline with Python 3.11 or later.

```sh
mkdir -p reports
python3 dashboard.py --demo --output reports/queue.html
```

The demo has two teams, four repositories, eleven pull requests and two blocked issues. No accounts or services are involved.

1. Start with **Needs action**. Six items need attention. Team A has the oldest outstanding review, checkout #91.
2. Select **Team B**. Two overdue reviews and a blocked issue remain. A reviewer can pick up ledger #77 while the lead checks who can decide the refund policy in #78.
3. Switch to **All items** to find drafts and approvals. Ask which draft needs a design decision before assigning another build.
4. Explain what changes in this meeting. A good answer includes a decision owner, a next step, and a check-in time. Raw counts alone tell you little about engineering effectiveness.

The filters affect the worklist only. Cards and bars retain the complete team context. With JavaScript disabled the page shows all items. Synthetic entries have no links.

## Use your repositories

Install [GitHub CLI](https://cli.github.com/) and use an approved identity with read access to repository metadata, pull requests and issues on GitHub.com. Check `gh auth status`. The script uses [read-only GraphQL queries through gh api](https://cli.github.com/manual/gh_api). It has no write or messaging operation.

Replace the example names below. Run from the factory root.

```sh
mkdir -p reports
python3 dashboard.py \
  --repo 'Team A=example/checkout' --repo 'Team A=example/catalog' \
  --repo 'Team B=example/ledger' --repo 'Team B=example/sync' \
  --review-hours 4 --hide-titles --output reports/queue.html
```

- Repeat `--repo 'TEAM=OWNER/REPO'` for every repository. Each repository belongs to one display group. For a shared monorepo, use a group such as `Shared`. Grouping follows the supplied mapping, independent of issue metadata.
- Omit `--hide-titles` to see item titles in the HTML. With this option GitHub skips the title field. Team names, repositories, numbers, timestamps and links remain visible. The queries request no assignee, author, reviewer, comment or issue body.
- The default issue labels are `blocked` and `status:blocked`. To include a separate hold queue, pass `--blocked-label blocked --blocked-label status:blocked --blocked-label factory:hold`. Any explicit label list replaces the defaults. Deduplication uses repository and item number.
- Check the UTC timestamp before acting. Refresh by rerunning the command. A failed query, partial GraphQL response or failed save exits nonzero and leaves the previous snapshot in place. Check the exit status before distributing a refresh. Large repositories can change during pagination.
- Store live snapshots in a restricted location. The tool creates owner-only files on POSIX and replaces the chosen HTML path atomically. The local report has no external assets, analytics or automatic network requests. Opening a real item follows a GitHub link. Keep live reports out of commits and public pages.

## Read the clocks correctly

| Queue | Clock and interpretation | Next move |
| --- | --- | --- |
| Within target / overdue | Count elapsed hours from the latest ready-for-review event or explicit review request. Fall back to creation. The default threshold is four hours inclusive. | Check the oldest work first during staffed hours. No off-hours pages. |
| Blocked issues | Time since the last GitHub issue update. A label change or a comment can reset the clock. | Confirm the actual dependency and when it began. |
| Needs changes | Time since the most recent recorded approval or changes request when GitHub's aggregate state requests changes. | Have the author address feedback and explicitly request another review. |
| Draft / approved | Draft age starts at PR creation. Approved age starts at the latest recorded decision. | Confirm readiness or check CI, branch protections and staging evidence in GitHub. |

An approval or changes request at or after the latest clock start can end a review wait. GitHub's aggregate [review decision](https://docs.github.com/en/graphql/reference/objects#pullrequest) takes precedence. When it is null, the latest approval or changes request is a fallback. An additional pending approval can keep a PR in the queue. A comment alone does not resolve it. A newer explicit request restarts the clock. A push alone does not.

This is a triage heuristic. API-visible decisions can include bots. Draft history, dismissed reviews, request cancellations, approvals that predate new commits and repository rules can make the displayed queue differ from the current review need. Check the PR before taking action. The snapshot cannot authorize a merge or verify independent reviewers. It does not measure staffed time to first substantive feedback, historical throughput or individual performance.

For an experiment, separately capture staffed minutes to first substantive feedback and rework after review. Compare similar work in the same service over time. Check whether review interruptions or defects increased before expanding the rotation.

## Verification

```sh
python3 -m unittest -v test_dashboard
```

The tests use local fixtures and simulated API responses. They check fresh review cycles, target boundaries, pagination, overlapping labels, escaped content, failed refreshes, read-only queries and title suppression.
