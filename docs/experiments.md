# Automatic research for a CI bottleneck

The rest of the tests finished minutes ago. One machine is still busy, so everyone waits. That gap gives us a practical experiment. Keep the same workers and checks, change how the checks are divided, and measure the time until the last machine finishes.

When tests run one after another, a different experiment can [surface failures sooner](lab.md).

For a larger search, [set an exploration budget](iterations.md). That runner explores a minimum number of distinct alternatives before focusing on promising ones. The quick comparison below always scores all five schedules.

## Run an experiment in two minutes

```bash
python3 tools/research.py demo
python3 tools/research.py plan refine examples/research/next.json
python3 -m unittest tests.test_research
```

The first command scores five scheduling functions against fourteen synthetic builds, locks the best qualifying function, then evaluates only that function on twelve later examples. The bundled case selects `refine`. It shows a 23.6% median modeled reduction on the held-out examples. The `snake` proposal fails because one training build gets 11.8% slower and its typical improvement misses the goal. These figures describe generated fixtures. They do not predict results in your CI system.

The second command previews which worker gets each check in a future build. For the bundled forecast it emits `[2, 2, 2, 0, 1, 1, 2, 1, 0]`. The first three checks go to worker 2. Every input position has exactly one worker. IDs start at zero. The preview accepts only built-in policies. No command starts CI, replaces a gate or promotes code.

## Bring a real question

1. Pick one independent test suite on equivalent parallel workers. Preserve required stages and sequencing. Avoid tests with shared mutable state, limited test accounts, exclusive hardware or known order dependencies.
2. Before analyzing results, agree on the goal, representative time ranges and rollback conditions. Example — reduce median critical-path time by 15% without increasing p90 or making any build over 10% slower.
3. Export an earlier training window and reserve a later, disjoint validation window with the same measurement method. Use 8–40 completed builds per file. Include realistic workload variation. Check for missing, skipped and cancelled work. This analysis assumes all checks ran.
4. Run the command below once on those windows. Keep the inputs, Git revision, result and decision together in approved private storage.

```bash
python3 tools/research.py tune reports/train.json reports/holdout.json --target 15
```

Use [train.json](../examples/research/train.json) and [holdout.json](../examples/research/holdout.json) as templates. Each file is a JSON array. One build looks like this.

```json
{
  "workers": 2,
  "estimate_ms": [200, 1200, 300, 800],
  "actual_ms": [190, 1300, 400, 870],
  "baseline": [0, 1, 0, 1]
}
```

Use consistent test ordering within each record. `estimate_ms` must have been available before that build, for example a rolling median of earlier observations. `actual_ms` records the observed durations. `baseline` is the assignment the team actually used. The sample baseline finishes when worker 1 completes 1,300 + 870 = 2,170 ms of work. A candidate assigning tests to `[0, 0, 1, 1]` would finish in max(1,490, 1,270) = 1,490 ms under the model.

Use 2–16 workers, 2–96 jobs per build and positive integer milliseconds up to 86,400,000. Every worker must receive work. Each JSON window is capped at 256 KiB. The future [preview file](../examples/research/next.json) contains just `workers` and `estimate_ms`. Avoid giving different runs identical estimate and actual arrays. Exact repeats are rejected to catch accidental copies. The tool cannot verify chronology, runner equivalence or the provenance of estimates.

## What the evaluator does

| Candidate | Assignment rule |
| --- | --- |
| `cyclic` | Distribute jobs round-robin in input order. |
| `in-order` | Give each next job to the least loaded worker. |
| `snake` | Sort by decreasing estimate and alternate direction across rows. |
| `longest-first` | Give each remaining longest job to the least loaded worker. |
| `refine` | Start with longest first. Try up to four pair exchanges from the busiest worker. Accept only exchanges that lower the predicted maximum load. |

Each candidate receives worker counts and estimates. The host checks its assignments, sums observed durations for each worker, and scores the largest worker total per build. Neither the model nor candidate supplies a score. The paired gain is `100 × (baseline − proposed) / baseline`. A candidate qualifies only when it meets the median gain target (default 10%), reduces aggregate elapsed time, has no higher p90 using nearest rank, and stays within a 10% slowdown on every build.

The eligible policy with the best training median wins. Ties favor the lowest total elapsed time, then earlier policies. If none qualifies, the final file stays unopened. Otherwise, the evaluator locks one winner before loading the holdout. A failed final gate means KEEP. Choosing a runner-up would reuse the holdout. A successful result means DISCUSS. Take a new sample for any further search.

The model omits setup, cache warming, machine contention, queue delay, early cancellations and scheduler overhead. Total test workload stays fixed. A reduction in modeled elapsed time is no guarantee of cheaper infrastructure or recovered engineering hours. Confirm the change in real CI on a separate lane before considering adoption. Compare against actual wall time, cost, flaky results and missing tests. Require normal peer review and leave the original assignment available for rollback.

## Optional custom candidates

The five built-ins and demo use the Python standard library alone. An engineer can supply a function with the interface `assign(estimate_ms, workers) -> list[int]`. For an additional local proposal, prepare the pinned Docker image described in the [runbook](runbook.md) and use a trusted local Docker installation.

```bash
python3 tools/research.py tune examples/research/train.json examples/research/holdout.json \
  --candidate examples/research/proposal.txt
```

Keep candidate source as plain text outside Python import and test discovery paths. The [example](../examples/research/proposal.txt) changes how ties are resolved. Custom source executes only inside the factory's restricted Docker runner with networking disabled, no host mounts, a read-only root filesystem and bounded temporary storage. The driver sets a three-second process CPU limit. Each Docker run has a 45-second limit, 256 MiB memory limit and a 64 KiB combined output limit. Use a dedicated runner for untrusted work. A container shares the host kernel.

Optional paid generation. Only with organizational approval for the data and provider, set an authorized `OPENAI_API_KEY` and add `--generate 1` to a `tune` invocation. The default model is `gpt-5-mini`. `--model` selects another compatible model. The request sends the problem statement, target and prior aggregate training results, including policy names, pass status and rounded median gain. Source, per-build records and held-out results stay out of the prompt. The second proposal, if requested, also sees the first proposal’s aggregate results.

The total custom proposal budget is two, including local and generated functions. A direct OpenAI proposal uses one request capped at 8,000 output tokens. A [Claude Code proposal](claude-transport.md) uses one invocation, which can make several billable requests. Set a provider spending limit separately. The runner checks image availability before paid generation. Each external function is limited to 8,192 UTF-8 bytes. It runs twice per evaluation window in fresh containers with reversed input order on the second pass. Invalid assignments, inconsistent responses or runner errors abort the experiment. There is no fallback to executing an external function on the host.

## Make the evidence useful

The demo and tune commands write owner-only JSON files under the ignored `reports/` directory. They contain input digests, candidate scores, rejected gates, the selected policy, final assignments when evaluated and any custom source as untrusted text. Keep these artifacts private. A Git ignore rule is not access control. A successful command can still return KEEP. Read the report's `decision` before discussing a change.

When generation is enabled, the CLI also opens an owner-only `.usage.jsonl` file with the same stem. It preserves model and token details returned by the provider, including responses received before a later validation failure. A missing or empty record does not establish zero spending. Reconcile usage with provider billing.

A useful research note takes five lines.

- Which user or developer wait was expensive?
- What changed, which inputs were frozen and who verified the test coverage?
- What won on fresh data, what failed and where could the model be wrong?
- What did an actual shadow run cost and how much elapsed time did it save?
- Who can roll this back and when will the team review it?

Keep the proposal, measurement and decision separate. This evaluator covers independent CI checks. For another objective use your project’s own test. See the [sources and comparisons](appendix.md).

## Optional Claude Code proposals

For an authorized provider run, choose `--model claude-code:sonnet` with the existing `--generate` option. The [Claude Code transport](claude-transport.md) requires an approved API key. This changes the proposal source. The fixed evaluator, Docker requirements, holdout and maximum proposal count still apply. The [interactive research skill](day-one.md) drafts an experiment for any stack. It never starts this program.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
