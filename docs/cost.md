# Reconcile model usage after a run

A rejected proposal may teach the team something valuable. It can also appear on the bill. Count failed attempts alongside the one that worked when you assess the cost of discovery.

Run `tools/cost.py` locally after one build or a [parallel batch](parallel.md). It uses Python 3.11+ and local files, with no network calls or API key. Keep the logs private. They contain model identifiers, response status and token counts.

## Read the report

Use the paths printed by the build, batch or [research trial](experiments.md). The following are example paths.

```sh
python3 tools/cost.py runs/batch-01
python3 tools/cost.py runs/batch-01 --prices prices.local.json
python3 tools/cost.py runs/batch-01/task-one/usage.jsonl --prices prices.local.json --json
python3 tools/cost.py reports/research-ID.usage.jsonl --prices prices.local.json
python3 -m unittest -v tests.test_cost
```

For a single build, its directory and its `usage.jsonl` are equivalent. A batch uses `summary.json` and each task's `usage.jsonl`. Select one batch at a time. The command scans one level of task folders. For generated research proposals, pass the individual `*.usage.jsonl` file. It looks for the matching `*.json` report.

## Supply the rates you actually pay

Copy [examples/prices.json](../examples/prices.json) to `prices.local.json`. The sample prices and model are fictional. Replace the model ID and all three numbers for each model using the rates applicable to your account, region, service tier and time of the run. Use USD per million tokens. Repeat the entry for every model you use. Omit `--prices` for token counts only.

```json
{
  "usd_per_million_tokens": {
    "example-model": {"input": 2, "cached_input": 0.5, "output": 8}
  }
}
```

The resolved model ID takes priority. If its exact rate is absent, the requested model ID is tried. Check `rate_keys` and `fallback_responses` in JSON to confirm this assumption. No prefix matching or guessed rates are used. Prices must be nonnegative JSON numbers with at most 12 decimal places.

A response with 1,000 input tokens, 400 already cached and 200 output tokens costs an estimated $0.003 at the sample rates. The 400 cached tokens are already included in the 1,000. Charge 600 ordinary input tokens, 400 cached input tokens and 200 output tokens.

```text
(600 × 2 + 400 × 0.5 + 200 × 8) / 1,000,000 = 0.003 USD
```

## Act on missing evidence

| Exit | Meaning | Next step |
| --- | --- | --- |
| 0 | Recorded counts match the local completion records and supplied rate coverage, if requested. | Compare the estimate with the provider statement. |
| 1 | Partial report. Valid responses still contribute to the subtotal. | Read the warnings and check exact model IDs, failed jobs, interrupted files and provider usage. |
| 2 | Invalid input, pricing or unreadable files. | Check the file paths, format and permissions. Correct the configuration before rerunning. |

- A successful single-attempt build expects three responses, one for implementation and two for review. A completed iterative agent run uses its recorded count of three to five. A completed demo or local check expects none. A finished research report supplies its own request count. Failed, still-running or unconfirmed jobs have unknown coverage. Skipped tasks expect no calls.
- A non-completed response with complete counters contributes to the estimate and triggers a warning. Missing counters, including unknown cache hits, exclude the whole response from pricing. Known counters are still reported individually. Invalid rows are counted separately. Unknown prices leave the response unpriced. A null subtotal means no amount could be calculated.
- JSON subtotals are decimal strings. Use `totals.usd_subtotal` once. The per-model rows are its breakdown. Do not add both or combine logs from overlapping runs. The local format has no provider request ID for deduplication.
- A timeout or crash may leave no response record. The estimate excludes unrecorded attempts, infrastructure, taxes, discounts outside the supplied rates and engineer time. Verify actual spend with the provider. Configure provider-side limits separately. The report cannot stop a build or cap spending.

## Claude Code accounting

A [headless Claude invocation](claude-transport.md) can include multiple API requests. The log records one summary per factory invocation. Cache writes and multiple resolved models do not fit this simple price table. Such rows remain unpriced. Reconcile provider bills and separately include interactive Claude subscriptions or usage, developer time and runner costs in any business case.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
