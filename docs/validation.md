# Verify your installation

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

A successful installation should let you trace one example from a goal to an outcome. Run these checks in a trusted checkout before your first exercise, after updates and when a release check changes. The default requires Python 3.11+ and a recent Git on Linux or macOS. It uses temporary repositories, requires no provider sign-in and starts no service.

```sh
python3 verify.py
python3 -m unittest -v tests.test_pipeline tests.test_tracker_github
```

The first command prints a result for each group. SKIPPED means that optional dependency has not been verified. A failed requested check returns a nonzero exit. For a full test name and traceback, run `python3 -m unittest discover -v`.

For a quick edit, rerun the affected test module first. For a complete check on a trusted checkout with two spare cores, try `python3 verify.py --jobs 2`. The workers must discover identical test lists, run whole modules and account for each successful test once. They share the checkout. Keep the serial default for tests that compete for the same resources. Optional Claude Code and Docker checks still run one at a time.

For individual modules, see the [test guide](../tests/README.md). The [tool directory](../tools/README.md) pairs commands with their guides.

## Check the components you actually use

| Command | Prerequisite | What success establishes |
|---|---|---|
| `python3 verify.py --claude` | A trusted native Claude Code CLI on PATH | Claude's strict validator accepts both project directories. No provider prompt is sent. |
| `python3 verify.py --docker` | Docker running with the reviewed [pinned image](../pilot.json) already present | A correct greeter patch passes. A tempting edit that trims valid names fails for the intended reason. |
| `python3 verify.py --claude --docker --json` | Both dependencies | Prints the combined result, including timings. Keep any saved diagnostics private. |
| `python3 -m benchmarks.worksheet_ui` | Optional Playwright for Python and Chromium | Compares all 39 budgets to the planner, completes the sample and checks the failed retry on narrow and wide screens. |
| `python3 -m benchmarks.replay_exploration` | No additional packages | Rebuilds the scheduling comparison from local measurements and checks both recorded commitments. |
| `node benchmarks/recall/tune.cjs` | Node.js 20+ | Cross-checks stopping rules on 1,000 histories and boundary cases. Add `--check` to reproduce the [40 settings and 2,000 fresh comparisons](../benchmarks/recall/README.md#how-we-tuned-the-rule). |
| `python3 tools/worktrees.py plan examples/worktrees.json --repo .` | A Git clone with local main | Resolves real paths and a base revision. Preview the [Herdr layout](herdr.md) separately before opening it. |

If the image is missing, follow [the lab](onboarding.md#3-bring-your-own-patch). The verifier never pulls an image. Confirm the CLI version and that the hidden `.claude` directory is present if validation fails. Managed environments can have stricter permission and data policies.

## Project launch and contract checks

```sh
python3 -m unittest -v tests.test_session tests.test_contract tests.test_worktrees tests.test_start
python3 -IB contract.py demo
python3 -IB examples/contracts/replay.py
```

The [launcher](sessions.md) tests use temporary Git repositories and replace the client launch with a test double. Check your installed client separately. Preserve existing work before any local trial. A second attempt to claim the same project should stop. The [model](contracts.md) tests include 243 small transition systems, stale approvals, missing success examples, changed limits and a comparison with SQLite. The demo should expose a double discount, check the repair across nine states and replay eight required examples. Four of six split-update schedules should produce a wrong total. All six guarded updates should give $25.

With Node.js 20+, `node benchmarks/contract_lab.mjs` compares the interactive exercise with a separate enumeration of both JSON models. It exercises the controls with a minimal document stub. Check appearance, focus and screen reader behavior separately in a browser.

For a second calculation of the checkout example, run `node benchmarks/contract_mutations.mjs`. It fills a table of every possible state and checks the [62 recorded edits](contracts.md#challenge-the-model). The Python test reads the same expected outcomes without requiring Node.js.

## Verify the monitoring handoff

In the [two-report exercise](tutorial.md#monitor), first confirm the release revision on the delivery board. Then select the service receipt explicitly. Look for the simulation label, deployment 33 and a `p99` concern. The assistant should never claim live service health or take a release action.

```sh
python3 -m unittest tests.test_canary tests.test_codex_skills tests.test_claude_skills tests.test_portable
```

The offline tests check the receipt produced by the example, the accepted paths and the shared skill instructions. To check an installed assistant, ask it to explain only `reports/tour/health.json`. Expect a standalone reading without a prior matching snapshot. A request for `runs/tour/health.json` must stop before reading. Do not grant extra permissions.

## Check the statistics exercise

Run `node benchmarks/sensitivity.mjs` with Node.js 20 or newer. It checks both settings in the six-test puzzle. It also compares all 120 pairs, the three recommendations, the median, the p90 and the interval endpoints with the saved results. The script exercises a minimal document object.

Open [the offline page](../examples/iterations/sensitivity.html) locally. On GitHub download the raw file first. In the six-test puzzle, the move should cut the wait from 15 to 14 seconds. Check the box with Space and it should increase the wait from 10 to 12 seconds. Change the setting back. In the separate simulation, use the scenario selector and keyboard arrows on the slider. In order, expect median gains of +8.07%, −5.08% and +5.52%. For the last case, move to position 1. A slowdown above 10% should prevent a recommendation even though the median improved. [Work through the calculation](math.md#did-the-team-really-save-time).

## Goal sessions

From a trusted checkout, run `python3 -m unittest -v tests.test_goal_install tests.test_practice tests.test_goal_page tests.test_claude_skills tests.test_codex_skills`. Try [two separate projects](parallel-work.md) to check real behavior in your setup. The installer and the offline composer start no agents themselves.

| Check | What ran | What remains |
|---|---|---|
| Codex CLI 0.172.0-alpha.2 and Claude Code 2.1.346 | A scripted local model provider requested native subagents through each client. Two sessions per client overlapped with two workers each. Each session received its own two test markers. The control prompt loaded no coordinator. | Live model decisions, service limits, host permissions and confidentiality under arbitrary prompts. The marker check cannot prove isolation. |
| Local implementation | Each client used its real tools in a disposable JavaScript project. A scripted response requested a failing check, one coordinator edit and a successful rerun. An independent check confirmed the expected and preserved cases. | Real project builds and tests, approvals and production behavior. |
| Kiro CLI 3.10.2 | The command metadata and offline migration checks passed. | Signed-in skill selection, delegation and editor behavior. |
| Goal composer | Keyboard, example selection, command prefixes and manual copy fallback in an offline browser across widths from 320 to 1440 pixels. | Actual clipboard policy in your browser. |

For a first rollout, check the reported worker count and the final diff. A client may run one assignment at a time, require permission or lack delegation. Verify the reported checks in the project before sharing the change.

## Portable skills

From the Factory root, run `python3 -m unittest -v tests.test_portable tests.test_project_build tests.test_research_explore`. The checks use temporary projects. They cover setup conflicts, a repeated install, link and path restrictions, interrupted writes, the three clients' instruction formats and the Kiro guide's explicit permissions. The optional local `--scope` check reads the selected files separately. It cannot control a model’s future reads.

| Check | What ran | What remains |
|---|---|---|
| Codex | CLI 0.172.0-alpha.2 selected each of four [installed skills](project-build.md) in isolated sessions. Build and research each read one selected TypeScript file on request. A plain question selected none. | The local provider returned fixed responses. Verify actual model behavior under your policies. |
| Claude Code | CLI 2.1.346 accepted the installed skills and agents in strict validation. A local test provider received the selected Java and YAML files together and one TypeScript file separately. The project stayed unchanged. | This tests the requested reads and transport. It cannot show how often a live model chooses the right files. |
| Kiro | The [Agent Skills reference validator](https://github.com/agentskills/agentskills/tree/83021e2be457a9b6679148719c1f6074f0ad975e/skills-ref) accepted the seven standalone definitions and the four installed with `--with-build`. Kiro CLI 3.10.2 identified the guide as V3-only in an offline upgrade dry run. | Full agent validation and chat require sign-in. No signed-in Kiro session or IDE test was run. Automatic selection is client-controlled. |
| Java and AWS | Corretto 17 and OpenJDK 21 ran the [SQS model](../examples/java-sqs/README.md). A missing setting lost B. A separate offline SAM translation verified the event mapping with and without that setting. Selected [public sample files](appendix.md) passed path and text checks. | No live AWS service, throughput, delivery guarantee or cloud bill was evaluated. |

For a signed-in Kiro acceptance check, run `kiro-cli agent validate --path .kiro/agents/factory-guide.json` in the trusted checkout. Select the guide, check the three commands, and try the [two research prompts](kiro.md#standalone-planning) in separate fresh sessions. The first should ask for no file reads. The second should request only the two named files. Decline any other access. A normal greeting should cause no Factory task, file access or edits. Test `/factory-goal` separately with the regular Kiro agent in the [Checkout practice folder](parallel-work.md).

## What the release checks covered

These results describe the tested examples. Repeat the relevant checks on your own installation.

| Surface | What ran | What still requires your service |
|---|---|---|
| Python and Git | The offline suite, including temporary Git repositories, overlapping work detection, branch drift, repeated tasks and failed approvals. | Actual repository rules, service dependencies and supported tool versions. |
| Offline suite speed | [52 paired command comparisons](../benchmarks/verification/README.md) on a frozen 458-test revision. Median paired reductions were 40.6% on CPython 3.12 and 39.2% on 3.13. Total CPU time rose about 11%. | Measure on your own host. Test changes, resource limits and contention can all change the result. |
| Local checks | [Two trials of 40 matched Docker pairs](../benchmarks/README.md) with identical decisions and median reductions of 25.5% and 23.9% using two workers. | Repeat on your own machine. Eighteen of 80 pairs were slower. |
| Docker | Network-disabled checks of a correct and an incorrect patch, plus the three-proposal agent rehearsal. | Independently reviewed image contents, real tests, CI containment and integration contracts. |
| Claude Code 2.1.346 | Strict validation. The native CLI loaded seven commands and six agent definitions against an isolated local response fixture. The writing command had Read and Write. The other commands had Read. The headless adapter received only the structured output tool. | Live model quality, billing, retention, account permissions and organization settings. |
| Codex CLI 0.172.0-alpha.2 | A clean, network-restricted session discovered all seven standalone repository skills. A second [local simulation](codex.md#verify-discovery-and-limits) found only the requested instruction body in each of seven fresh sessions. A plain question loaded none of them. | Your CLI version, account, runtime permissions and model compliance. No live model turn was requested. |
| Shared packages | A nested catalog, [two real manifest samples](../benchmarks/package-maps.md), new downstream callers, changed examples, stale revisions and unrelated changes. Discovery was tested on 300 manifests and the map on 2,000 packages. | Actual dependency coverage, owners, deployed versions and consumer tests. |
| Review context | [Seventy contexts](../benchmarks/routing.md) in three views, with independent human-declaration controls. | The exercise illustrates how a false claim of harmlessness can miss consequential use. |
| Shared change | [Human-only inputs](../tests/test_handoff.py) covering an API, UI and Go, TypeScript and Python labels. Mixed documents stop before the writer, Docker or publication. | These labels have no compiler integration. Verify behavior in the target project. |
| Existing tests | [Go 1.25.14 and a TypeScript client](../examples/welcome/README.md) with Node 24.22.3. The [JUnit comparison](junit.md) caught the 2/3 pass swap and recognized the 3/3 repair in real Node, pytest and JUnit Jupiter reports. | Confirm runner status, test inventory and assertions. A missing test in both reports is invisible. |
| Human review | The pinned greeter passed two of four visible examples before the change and all four after it. The manual policy exercise reached `AUTHOR_ELIGIBLE`. Tests include invalid and stale evidence, changed types and missing approvals. | Trust in the operator and CI, real policy, behavioral correctness, human authorization and rollback. |
| Build to draft | Two concurrent factory builds plus a design-gated build used the real CLI and Docker with local simulated provider and GitHub responses. The checks covered usage recording, both reviews, the draft request and the resulting tracking command. | Live access, model decisions, branch permissions, Actions triggered on push and human approval. |
| [Interrupted writes](runbook.md#if-draft-creation-loses-its-connection) | A 44-case response matrix checked missing or mismatched identities and a valid draft. Six disposable Git trials exercised lost replies, wrong replies, an existing branch and normal completion. The tool sent each write at most once. | Verify GitHub state after an interruption. A missing response cannot prove a write failed. |
| Herdr 0.9.5 on Linux | A disposable local session opened five tabs for two synthetic worktrees. Two suites ran concurrently. Repeating the request reused the verified workspace. An overlapping task in a separate manifest was refused and changes to a worktree prevented reopening. | Your shell startup scripts, local session and machine configuration. |
| [Parallel plans](worktrees.md#compare-plans-across-clones) | 32 local clones and 64 worktrees all passed their own checks. Comparing the inputs found all eight planted writer/reader overlaps and four writer/writer overlaps. Separating the tasks into groups of 52 and 12 cleared the declared overlaps. A separate 1,000 generated scenarios matched a path-component comparison. | Actual ownership, base revisions, undeclared inputs, shared resources and service contracts. These groups describe file independence only. |
| Delivery tracker | Live read-only observations of a GitHub Pages success, a merged PR with no corresponding release record and pushes without CI. Synthetic tests cover stale results, failures, retries, competing reports, repeated revisions and incomplete evidence. Overlapping selectors shared one lookup per revision per observation. | Your deployment provider, artifacts, rollout stages, alert thresholds and customer journey. |
| Browser | Checked filters, pinned tabs, reload behavior and narrow screens. Synthetic examples were served on loopback where local file URLs were restricted. | Your browser's treatment of downloaded HTML and your data-sharing rules. |
| Service health | In the simulation, [PR 218](canary.md) deployed successfully but exceeded p99 limits. Offline tests cover all four outcomes, expired data, control mix and competing deployments. | Confirm the running versions and trusted telemetry in your own service. |
| Research | [Forty distinct scheduling policies](iterations.md), holdout checks and a [controlled comparison](comparison.md) of two local test harnesses. | Effects on your real costs, waiting time, quality and delivery outcomes. |

No live paid model, remote issue creation, PR publication, merge or deployment was needed for these checks. A local result cannot authorize a release.

### Check the reviewers

Run `python3 -m unittest -v tests.test_factory tests.test_claude_cli tests.test_release tests.test_tracker_github`. The offline examples include a response that gives two different approval values, a refusal alongside a positive review, a builder that names the wrong file and an ambiguous deployment status. Each is rejected. The normal review can include a separate reasoning item.

A separate rehearsal used the native Claude Code CLI with simulated replies. An empty patch, a regression and an operational veto each stopped new tasks. Work already underway could finish. A repeated proposal ended the iterative run. All four cost reports identified incomplete coverage.

### Follow one candidate across the handoffs

A local rehearsal used a real Git repository, the Claude Code CLI with fixed replies, Docker checks and a simulated GitHub API. Changed issue text invalidated the first approval before any write. Restoring the approved inputs produced a draft on its own branch. A separate test step constructed a two-parent merge commit with the same tree and a different SHA.

The tracker followed that PR across 17 observations and a final retirement. A production success for the PR head was insufficient for the merge commit. A staging success for the merge left production awaiting its own evidence. Missing responses led to Incomplete. A confirmed deployment allowed a separate service check. After retirement, the prior success could no longer support a new check.

### Longer watches and interruptions

A fixed version of the tracker followed 100 simulated pushes through 340 refreshes in just under five hours and 40 minutes. The release candidate replayed all 34,000 observations at accelerated speed. The status and receipt counts matched at each refresh. A separate 340-round simulation of GitHub reads gave the same revision selections, status results and incomplete reads on the original and updated builds.

- One tab per push. Two Chromium tabs followed separate pushes of the same SHA for 150 observations, including changes that fell outside the selected filter. A third tab deliberately received stale data. It warned about the overdue refresh and resumed on its original push. The final display also passed the [browser exercise](pipeline.md#verify-the-tab-behavior) at four screen sizes.
- Incomplete reads. A local GitHub CLI fixture cycled through 12 conditions ten times. These included explicit access denials, rate limits, a conflicting response, an inactive deployment and recovery. An independent live read reproduced the contrast between no matching records and a denied deployment read. No permissions changed.
- Receipts and interruptions. Nine local scenarios checked [which system reported deployment](pipeline.md#identify-the-source-of-a-success). A supplemental success could not fix a denied read. Forty interruption exercises across Python 3.11–3.14 checked saved reports and restarting the observer.

These were bounded local tests. They cannot measure an external API's availability or establish that every short-lived event will be seen.

## Teach by reproducing failure

Have the reviewer write down the expected outcome for a blank name, a padded name and a nonbreaking space. Give the author only the public requirements. Run the [pair exercise](onboarding.md). Ask the reviewer to explain how a patch could satisfy a weak test and still harm a user. End with one observed failure, a reproducible repair, and an explicit list of risks left to staging.
