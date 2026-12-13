# Engineering Factory

**Make a small change, prove what still works, and follow the exact revision into an environment.** Use your usual editor, Codex or Claude Code. Start with the smallest useful check. Add a shared specification, more builders or a research experiment only when they help a decision.

[First lab](docs/onboarding.md) · [Your own project](docs/day-one.md) · [Codex](docs/codex.md) · [Claude Code](docs/claude-code.md) · [What is different](docs/why.md) · [Validation](docs/validation.md)

## Start here

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 start.py
```

Open the printed **index.html**. Two patches pass three of four tests. Choose which one to keep, then reveal the answer and the final diff. The checks run locally against synthetic examples. Code proposals, reviews and pipeline events are scripted.

Use Python 3.11+ on Linux or macOS. From an extracted ZIP, run only the last command. The exercise requires no keys, model subscription, GitHub account, Docker or server. It adds no hooks, scheduled jobs or background agents.

## Choose a path

| Today’s work | Start here | Keep it small |
|---|---|---|
| Fix a known behavior | [Your project](docs/day-one.md) or the [five-minute Python example](docs/day-one.md#practice-the-local-test-in-five-minutes) | Show the original failure, the correction and one preserved case. Continue with the project's usual tests. |
| Clarify a disputed requirement | [A short interview](docs/spec.md) | Ask the question that would change the implementation. Stop when the answer and its test are clear. |
| Change a shared contract | [System map](docs/architecture.md) and [optional specification](docs/spec.md) or [human handoff in any language](docs/spec.md#a-human-handoff-in-any-language) | Name direct callers and their checks. A relevant change invalidates the plan. |
| Run several changes | [Worktrees](docs/worktrees.md), [Herdr](docs/herdr.md) and [parallel builds](docs/parallel.md) | Give each writer a separate branch and avoid shared mutable inputs. |
| Decide who needs to review | [Risk guide](docs/review.md) | Follow repository rules. Send uncertain, consequential or complex work to an independent peer. |
| Explain a branch in any language | [Local change summary](docs/change.md) | Compare two commits, check affected packages and bring up to three questions to a peer. |
| Compare tests you already run | [JUnit reports](docs/junit.md) and [Go with TypeScript](examples/welcome/README.md) | Spot a lost test or a new failure even when the total number passing looks fine. |
| Follow a release | [Delivery tracker](docs/pipeline.md), [service window](docs/canary.md) and [review queue](docs/dashboard.md) | Check the actual merge revision, target environment and service journey. |
| Improve a slow build | [Research lab](docs/experiments.md) and [40 trials](docs/iterations.md) | Test a specific hypothesis against a baseline on fresh data. Keep the current approach if it wins. |
| Try a provider-backed build | [Private pilot](docs/runbook.md) and [implementation agent](docs/agent.md) | Set a call budget, approve scoped data, inspect tests and independent critiques, then decide whether to publish a draft. |

**For a routine edit**, follow your normal development loop. If the [local check](docs/onboarding.md#3-bring-your-own-patch) fits, run it on the selected files in Docker. No model or GitHub calls occur. On a machine with two spare cores, the optional [two-worker check](benchmarks/README.md) can shorten this step. A complete design document, system catalog, AI critic and extra review tool are all optional.

## Use one skill in Codex or Claude Code

Start `codex` or `claude` inside a trusted checkout. Type **one** of the following inside the interactive client. These are independent requests. Normal provider charges and organization policies apply. No global plugin installation is needed.

| Intent | Codex | Claude Code |
|---|---|---|
| Challenge one assumption | `$factory-grill Show Guest for blank names` | `/factory-grill Show Guest for blank names` |
| Draft a short contract | `$factory-design Preserve all nonblank names` | `/factory-design Preserve all nonblank names` |
| Explain a reviewed packet | `$factory-map reports/ticket` | `/factory-map reports/ticket` |
| Propose one isolated candidate | `$factory-build demo hello-01` | `/factory-build demo hello-01` |
| Ask for a fresh independent critique | `$factory-review runs/hello-01/evidence` | `/factory-review runs/hello-01/evidence` |
| Compare research approaches | `$factory-research Which CI check first?` | `/factory-research Which CI check first?` |
| Explain a saved observation | `$factory-monitor reports/tour` | `/factory-monitor reports/tour` |

The file-based commands require preparation. Follow the [Codex walkthrough](docs/codex.md) or [Claude Code walkthrough](docs/claude-code.md) to reserve a fresh folder, run the tests separately and inspect the saved evidence. Only the builder is instructed to write one new candidate file. The other six skills are read-only. Instructions alone cannot enforce isolation. The optional [Claude Code transport](docs/claude-transport.md) is a separate API-backed route.

**Review policy.** No skill chains itself or runs at session start, file save, commit or push. A person can request an independent critique in a fresh context. A small change may be eligible for an explicit human author's decision only when the maintainer's policy and repository rules permit it. No agent approves, merges or deploys. The [factory retrospective](docs/retrospective.md) is started manually once a month by default, with a weekly option. It can suggest one experiment. It cannot update its own instructions.

## See which packages could break

```sh
python3 spec.py demo --out reports/ticket
python3 architecture.py --demo --output reports/map.html
```

Open `reports/map.html` and select **greeter**. Follow the path from a shared package to a receipt or the storefront. To prepare your own local map, start with [manifest discovery](docs/discovery.md). Keep code in its original repositories. Record revisions and ownership in a [small private catalog](docs/catalog.md), with optional digest-pinned child catalogs. Have owners check missing runtime dependencies before acting.

Changing a shared library? Check **which extra tests might run** as well as what ships. In the [AutoRA and Archon examples](benchmarks/package-maps.md), the scan flagged twelve optional or development relationships separately from the release graph.

![Example system map tracing the greeter to two direct consumers and two indirect consumers](docs/images/system-map.png)

## Run two changes side by side

In a Git clone, preview a workspace for a CSV export and an independent cost test. These commands create only the local report. They work without Herdr.

```sh
mkdir -p reports
python3 worktrees.py plan examples/worktrees.json --repo . > reports/worktrees.json
python3 herdr.py preview reports/worktrees.json
```

The layout has five tabs. **Research** compares approaches. **Build csv-export** and **Build cost-rounding** each use their own branch and working files. **Review** checks scope and tests. **Observe** follows the release. Use the [worktree instructions](docs/worktrees.md) to create the branches, then [open the reviewed layout](docs/herdr.md) or use normal terminal tabs. Starting shells launches no model or monitoring job. Git worktrees share repository metadata and permissions.

If several developers are changing the same area from different clones, [compare their worktree plans](docs/worktrees.md#compare-plans-across-clones) once. Find the conflicting tasks and let unrelated work continue.

## Follow a push through deployment

```sh
python3 pipeline.py --demo --out reports/tour
# Use gh auth status first. Substitute your repository, branch and target environment.
python3 pipeline.py --repo OWNER/REPO --branch main --target production --watch 90 --cycles 20 --out reports/delivery
```

Open the output folder’s `index.html`. Pick a push, then **Open in separate tab**. The tab keeps following that push even if the same commit is pushed again. Use `--pr 42` to follow a pull request through a squash or merge.

Check the target, time and [source of the success](docs/pipeline.md#identify-the-source-of-a-success). **No evidence** means the tracker found no matching record. **Incomplete** means it could not verify the result. A [denied read](docs/pipeline.md#when-the-queue-works-but-the-deployment-is-unverified) can affect deployment history even when the PR queue loads normally.

![Delivery tracker showing six example revisions and the failing test for PR 219](docs/images/delivery-tracker.png)

## Explore the included reports

For a quick tour, open these local HTML files from the downloaded source. They contain only synthetic data. On GitHub, download them before opening.

- [System map](examples/architecture/demo.html) — browse two domains, four repositories and ten connected packages.
- [Delivery tracker](examples/pipeline/demo.html) — follow each revision through checks, merge and deployment in a separate tab.
- [Review queue](examples/dashboard/demo.html) — rehearse a team handoff and try [scheduled review hours](docs/dashboard.md#count-only-scheduled-review-hours).
- [Interactive trial record](examples/iterations/report.html) — inspect all 40 schedule proposals and the fresh evaluations.

## Reproduce an individual step

The rehearsal runs two isolated copies of the greeter exercise while a separate research job compares CI schedules. Tests run on local fixtures. Candidate code, model reviews and delivery events are scripted. These exercises cover different stages and use independent synthetic datasets. They cannot publish anything.

Run individual steps when you want to inspect how a decision was made.

```sh
python3 factory.py demo
python3 release.py examples/release.json
mkdir -p reports
python3 dashboard.py --demo --output reports/queue.html
python3 lab.py demo
python3 agent.py demo
python3 iterate.py demo
python3 -m unittest discover -v
```

For `factory.py demo`, open the printed folder for `change.diff` and `evidence.json`. The queue and pipeline examples are synthetic. Open `reports/queue.html` in a browser.

| Test | Original | Proposed | Why it matters |
|---|---|---|---|
| Named greeting | Pass | Pass | Existing behavior survives |
| Blank and padded names | Expected failure | Pass | The new test detects a missing behavior and rejects overcorrection |

Try trimming **every** name. The named greeting still passes, but the padded-name check catches the mistake. The [first lab](docs/onboarding.md) shows how.

## Pick the smallest workflow that helps

| Need | Entry point | Authority |
|---|---|---|
| Group tickets into waves and identify conflicts | `release.py` | Local preview. Optional explicit issue creation in a private repo |
| Verify an edit from a human or a different coding tool | `factory.py check` | Four Docker checks, plus two optional design example runs. No provider or GitHub calls |
| Generate a candidate for an approved issue | `factory.py plan`, then `build` | Read GitHub, submit scoped data to the chosen provider, write local evidence |
| Get a change into the review queue | `factory.py draft` | Revalidate the inputs, run checks again, create a branch and draft PR |
| Iterate against an approved function design | [agent.py](docs/agent.md) | Up to three proposals, followed by separate tests and reviews. No remote writes |
| Run independent approved builds | [parallel.py](docs/parallel.md) | Check conflicts, isolate outputs and cap concurrent work and factory invocations |
| Follow a push or PR into an environment | [pipeline.py](docs/pipeline.md) | Read-only per-change workstreams with commit-specific evidence and observed transitions |
| Test a numerical optimization | [research.py](docs/experiments.md), [iterate.py](docs/iterations.md) | Offline solver comparison and adaptive 40-trial search. Optional paid proposals in research.py |
| Review costs and evidence for autonomy | [cost.py](docs/cost.md), [readiness.py](docs/readiness.md) | Reconcile recorded usage, flag missing data and test agreed promotion criteria |
| Locate waiting work | `dashboard.py` | Read-only GitHub snapshot, optionally omit titles |
| Test a faster feedback loop | `lab.py` | Measure or replay local checks and report a decision for discussion |

### How a live run works

1. A person chooses the outcome, writes a counterexample, scopes files and approves a design. The planner can create issues from a structured release file. A person applies `factory:ready`.
2. The factory reads the exact private branch and approved inputs. A human inspects the plan and passes its SHA-256 to authorize generation.
3. After confirming the baseline, one builder invocation proposes full replacements for named source files. Docker runs regressions and a separately supplied acceptance check against both revisions. Two fresh reviewer invocations inspect behavior and operational risk. A failure stops the run.
4. A human reads the diff and review reasons. An explicit second approval permits a draft on a new branch. Full CI, independent human review, staging, release, rollback and closing issues remain with the service owner.

This is a **pilot for small changes**, with a Python runner and bounded file context. It does not provision a service, start a scheduler, deploy, merge, or grant permissions. Models can share blind spots. Check [usage and costs](docs/cost.md) and [readiness criteria](docs/readiness.md) before expanding autonomy. A green isolated check covers only the configured scenario. Treat the configuration and evidence directory as trusted operator files.

Keep credentials, actual plans, customer data, internal URLs, snapshots and sensitive diffs out of this public repository, its issues and its forks. Use approved private storage. Read the [runbook](docs/runbook.md) before handling any internal code.

## Evidence and limits

- [How these choices differ](docs/why.md) connects the experiments, fast path and stop conditions to the underlying code. [Requirements research](docs/spec-research.md) covers Spec Kit, OpenSpec and when to build a catalog.
- [A controlled comparison with the Archon reference](docs/comparison.md) exposed an incomplete Unicode check. After improving the fixture both runners rejected eight known faults and accepted two valid changes. The comparison concerns test design. It did not run a head-to-head trial of coding models.
- [Agent design choices](docs/agent-references.md) explain when to use a specialist tool and how the design gate and experiment loop draw on Helmick and Karpathy.
- [The 40-round ledger](examples/iterations/ci/rounds.csv) records the selected and rejected strategies. The strongest candidate regressed under accurate estimates. Read the [sensitivity analysis](docs/iterations.md) before considering a shadow trial.
- For large projects use approved CI, your existing human review and the release process for the whole service. A small fixture cannot predict a team's savings, defect rate or staffing needs.

## Verify your setup

```sh
python3 verify.py
# Optional when Claude Code and the reviewed Docker image are installed
python3 verify.py --claude --docker
```

The [validation guide](docs/validation.md) distinguishes native tool checks, synthetic scenarios and live read-only observations. The default suite needs Git. The Docker exercise must both accept the right patch and reject a wrong one.

With two spare CPU cores, try `python3 verify.py --jobs 2` for the full offline suite. [52 paired runs on one Linux host](benchmarks/verification/README.md) showed about 40% less elapsed time and 11% more CPU time. This option only parallelizes the factory's tests. [Checking a patch in Docker](benchmarks/README.md) has its own independent option.

## Design and maintenance

The [architecture research](docs/research.md) explains which ideas came from Archon, Ether, AutoRA and other approaches. These are references. None is a runtime dependency. See [suggested schedules](docs/schedules.md) for optional read-only jobs. To change the factory, run the tests and the deliberate failure exercise, review the new data boundary and have a second engineer reproduce the result.

## License

[MIT](LICENSE). Keep private plans, credentials and runtime evidence out of this repository.
