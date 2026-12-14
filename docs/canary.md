# Check a deployed service once

A release can reach production on time and still make a customer wait. Once the [pipeline tracker](pipeline.md) identifies the deployed revision, compare the experience on that version with the version still serving other customers.

This optional Python 3.11+ check compares a trusted local export for those two groups over the same interval. Run it by hand. It makes no network calls and cannot approve, promote, roll back or change a release.

```sh
python3 tools/canary.py demo
```

The synthetic [pipeline](pipeline.md) shows PR 218 deployed to production as deployment 33. The journey passes, and 11 of 10,000 candidate requests fail versus 90 of 90,000 control requests. The error rates are within the example limits. p99 rises from 260 ms to 430 ms, exceeding both the 350 ms ceiling and the allowed 80 ms increase. The result is `CONCERN`. Inspect slow requests and endpoint mix with the service owner. This example uses the fixture clock and makes no claim about a live service.

| Observation | Meaning | Check exit |
|---|---|---|
| `DEPLOYED_UNVERIFIED` | The deployment matches. No health export was supplied. | 3 |
| `INSUFFICIENT_EVIDENCE` | Resolve missing, stale, incomplete or incomparable evidence before drawing a conclusion. | 3 |
| `CONCERN` | Investigate a failed candidate journey or an observed limit breach. Control degradation can also indicate a shared service problem. | 1 |
| `WITHIN_POLICY` | All required indicators met the frozen limits for this one interval. | 0 |

Malformed input, uncertain deployment identity or an unwritable receipt returns 2. The demo returns 0 when the exercise completes. No exit code authorizes an action.

## Let factory-monitor explain the window

Rehearse in the full Factory checkout. The delivery command creates the folder. Use a fresh name throughout if this folder is already in use. The service command writes one new private file and refuses to replace an existing one.

```sh
python3 tools/pipeline.py --demo --out reports/tour
python3 tools/canary.py demo --receipt reports/tour/health.json
```

The two demos use the same synthetic rollout. The second command reconstructs the demo from fixtures. It does not read the first file or check a live service.

Inspect each file before asking your assistant to explain it. Run one chat command at a time.

| Evidence | Codex | Claude Code or regular Kiro |
|---|---|---|
| Delivery snapshot | `$factory-monitor reports/tour` | `/factory-monitor reports/tour` |
| Service receipt | `$factory-monitor reports/tour/health.json` | `/factory-monitor reports/tour/health.json` |

The board includes several changes. Locate deployment 33 for PR 218 in the board, even if the first summary focuses on a blocked change. The service receipt reports `CONCERN` and `p99`. The underlying check shows that 99% of candidate requests finished in 430 ms or less. The limit was 350 ms. A successful deployment and a latency concern can both be true.

The skill reads exactly one file per request. A fresh session may have only the receipt. Match the repository, change key, release, environment, deployment ID, time and simulation status before tying it to another report. The skill cannot reconstruct measurements from signal codes or certify present health.

For a real release, follow the steps below. To use the same skill, choose a new output such as `--receipt reports/pr-42/health.json` in step 5. If you keep multiple windows, choose a separate private report directory per window. Keep each original receipt.

## Use a trusted local export

1. Before viewing results, have the service owner choose the measurement definition, control release, critical journey, time window, sample floor, traffic plan and limits. Keep these choices in protected storage. Use [the sample policy](../examples/canary/policy.json) as a shape only. Its numbers illustrate this exercise.
2. After deployment, bind those choices to one exact change in a trusted `state.json`. Set `source` to `github` or `offline` to match the snapshot. Copy its repository, target, change key and full `release` SHA. Set `deployment_id` and `deployed_at` from the successful target's `id` and `time` in that change's `evidence.deployments`. For merged PRs use the merged release revision. The command rejects demo snapshots, historical or conflicting claims, and ambiguous targets.
3. Run the following with your own private paths. The missing export intentionally returns 3 and prints the frozen policy SHA-256. Record that digest in the export. The digest uses the factory's sorted JSON encoding. It detects changed content but cannot authenticate the owner or source.

```sh
python3 tools/canary.py check --state reports/pr-42/state.json --policy local/policy.json
```

4. Obtain one complete [observation export](../examples/canary/observations.json) from the trusted telemetry owner and a pipeline snapshot checked at or after the window end. Verify the running artifacts and routing separately. A snapshot gathered per SHA cannot see every replacement or establish which version served a request.
5. Compare once. Omit `--receipt` for console output only.

```sh
python3 tools/canary.py check --state reports/pr-42/state.json \
  --policy local/policy.json --observations local/observations.json \
  --receipt local/window-42.json
```

## Measurement contract

- Timing. Use timestamps with a timezone. Start at deployment success plus `warmup_seconds` (0–86,400). Measure both arms over exactly `window_seconds` (1–86,400). Include the start and exclude the end. Export at or after the end. At the end plus `max_age_seconds` (1–86,400), results expire. A new snapshot or a later export cannot extend that deadline.
- Attribution. Pin the deployment and distinct full control SHA. Scope the versioned `measurement` ID to one service and one agreed query definition. Supply both runtime SHAs. Record the candidate journey name, release, time and outcome (`passed`, `failed` or `unknown`). A valid failed journey remains a concern even if a metric is missing.
- Coverage and mix. Set each arm's `complete` only for full coverage of the shared interval. Set `comparable` only after confirming comparable assignment, geography, endpoints, clients and load. The observed candidate share must fall within the planned split plus or minus its tolerance. Both use basis points, so 1,000 ± 100 means 9% through 11%. Neither endpoint can be zero or 100%.
- Samples. Count every eligible request once under the same retry and timeout rules. Include failed requests and timeouts in errors. Require integer counts and the same latency population as the request denominator. Each arm must meet `min_requests` (at least 100). One observation in the upper 1% is a structural minimum. At 1,000 samples the upper 1% still contains only about ten observations. Choose a defensible minimum for the risks involved.
- Comparisons. Supply finite, nonnegative p95 and p99 milliseconds with p95 ≤ p99 and up to six decimal places. Compute each quantile over the complete distribution or compatible merged histograms. Never average percentiles. Use integer policy limits in milliseconds and errors per million requests. Absolute ceilings apply to both arms. Compare candidate minus control only for comparable samples. A value exactly at its limit is allowed. Zero control errors require no special ratio.
- Gaps. A fresh, attributable absolute breach still warrants investigation when the opposite arm is incomplete. Missing data alone never establishes success or failure. Stale or mismatched windows cannot support current claims. A favorable result describes these observations only. It does not establish statistical equivalence.

## Optional private receipt

`--receipt NEW.json` creates one owner-only file in an existing directory. Creation refuses an existing path. Invalid deployment identity yields no receipt. Protect both input files and console output. The receipt includes schema, kind, simulation flag, exact deployment identity, snapshot and assessment times, window end and expiry when established, policy digest, verdict and sorted signal codes. It omits counts, latency values, narrative, journey names and logs. Repository and target identifiers remain private. A receipt alone cannot prove current health.

Rehearse the file contract in a new temporary directory.

```sh
trial=$(mktemp -d)
python3 tools/canary.py demo --receipt "$trial/window.json"
python3 -m unittest tests.test_canary
```

[Google SRE](https://sre.google/workbook/canarying-releases/) explains representative canaries and why absolute limits matter when both arms degrade. [Prometheus](https://github.com/prometheus/docs/blob/a3b8f4859b5b03b570a4fe494c7a039930c35e6c/docs/practices/histograms.md) explains quantile aggregation. [Argo Rollouts](https://github.com/argoproj/argo-rollouts/blob/6ed0041767fd22d9e3e12dd1848a5d4915c5dadc/docs/features/analysis.md) illustrates how inconclusive evidence differs from either success or failure.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
