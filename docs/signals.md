# Refresh GitHub evidence

Use this optional read when a work item has a GitHub reference. The program register remains the source for outcome, owner, milestone and next decision. A merged pull request can support a delivery update. Release verification and customer impact need separate evidence.

## Use a private register

From the factory root, check `gh auth status` for GitHub.com. Use an approved identity with read access to the selected projects, their issues, pull requests and checks. Keep the register and output private.

```sh
mkdir -p reports
python3 portfolio.py --plan plan.local.json --github --output reports/portfolio.html
```

Omit `--github` to use only the local register. The sync makes no GitHub writes, changes no issue status and sends no reminders. It queries the chosen evidence links in each register. It does not scan repositories, read titles or comments, or retrieve author, assignee or reviewer identities. The register itself may contain private names or financial data.

## What the fields mean

| Field | Values | Decision |
| --- | --- | --- |
| `state` | Issues use `OPEN` or `CLOSED`. Pull requests also use `DRAFT` and `MERGED`. | Ask why a closed item was closed. Unmerged closures and discontinued work deserve context. |
| `state_reason` | Issues can return `COMPLETED`, `NOT_PLANNED`, `DUPLICATE` or `REOPENED`. Pull requests and unknown issue reasons return `null` (Python `None`). | Use [GitHub’s issue reason](https://docs.github.com/en/graphql/reference/enums#issuestatereason) to distinguish completion from cancellation or duplication. |
| `updated` | UTC date of the GitHub item's last update, formatted `YYYY-MM-DD` | A comment or metadata change can update it. Use the team's dated progress note for actual progress. |
| `checks` | `SUCCESS`, `FAILURE`, `ERROR`, `PENDING`, `EXPECTED` or `UNAVAILABLE` | Inspect a failure or missing result directly. A successful rollup alone cannot authorize a merge. |
| `review` | `APPROVED`, `CHANGES_REQUESTED`, `REVIEW_REQUIRED` or `UNAVAILABLE` | Follow the repository's actual approval rules. GitHub's aggregate decision does not establish reviewer independence. |

**Check work marked Done.** A PR in `CLOSED` state was closed without merging. An issue closed as `NOT_PLANNED` represents discontinued work. Both trigger **Verify completion** in the portfolio. The same warning applies to open items, drafts, duplicates and missing issue reasons. A merged PR or an issue closed as `COMPLETED` clears that particular warning. Ask for the replacement evidence or correct the register after review. For duplicates, follow the original item. The reader leaves the recorded work status unchanged.

Issues use `N/A` for both checks and review. The helper compares the returned commit ID with the PR head before reporting the [status check rollup](https://docs.github.com/en/graphql/reference/objects#statuscheckrollup). An explicit null rollup or [review decision](https://docs.github.com/en/graphql/reference/objects#pullrequest) produces `UNAVAILABLE`. A missing field aborts the refresh. This strict review field can differ from the [queue dashboard](dashboard.md), which can fall back to a recorded review for triage.

## Reuse the Python helper

```python
from signals import collect, validate_url

link = "https://github.com/AutoResearch/autora/pull/704"
validate_url(link)       # Offline. Returns True or raises ValueError.
snapshot = collect([link])
print(snapshot[link])    # state, state_reason, updated, checks, review
```

- Supply a list of exact `https://github.com/owner/repo/pull/N` or `https://github.com/owner/repo/issues/N` links. Remove query strings, fragments, trailing slashes, ports and subpages. Use the canonical repository name after a rename. The helper validates every link before any network call. Invalid input raises `ValueError`.
- `collect([])` returns an empty dictionary offline. Exact duplicates are read once. Results preserve the supplied URL keys. [GitHub CLI](https://cli.github.com/manual/gh_api) sends read-only GraphQL queries in groups of up to 20 links, with a 60-second timeout per group. Different groups can reflect slightly different times.
- Access failures, timeouts, malformed or partial responses, unexpected URL changes and mismatched commit IDs raise `RuntimeError`. The helper returns no partial result. Keep the previous report, check the timestamp and investigate the selected references and permissions before retrying.
- The helper does not cache API payloads or print raw GitHub errors. Treat the link list and report as restricted data even when titles are omitted.

Run `python3 -m unittest -v test_signals` to verify the reader with offline fixtures.
