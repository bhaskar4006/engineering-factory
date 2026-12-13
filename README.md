# Engineering Factory

Plan a small change, run a controlled experiment alongside it, verify the result, and follow the pull request to its deployment. The factory gives engineers the same evidence to inspect whether a person, Claude Code or another approved model proposed the patch. A person decides what to publish and release.

## Start here

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 start.py
```

Use Python 3.11 or later on Linux or macOS. Open the printed **index.html**. The rehearsal runs offline in a new folder each time. It needs no keys, model subscription, Docker or GitHub write access. From a downloaded ZIP, open the extracted directory and run just the last command.

| What you want to do | Where to start | What to look for |
|---|---|---|
| Learn the workflow with a teammate | [20-minute lab](docs/onboarding.md) | Make a plausible fix fail, then preserve the behavior it broke. |
| Develop in Claude Code | [Five project commands](docs/claude-code.md) | Draft a design, write an isolated candidate and ask a fresh agent to review evidence. |
| Keep multiple tasks open | [Git worktrees](docs/worktrees.md) and [Herdr tabs](docs/herdr.md) | Use one branch per writer, with separate research, review and observation tabs. |
| Verify the installation | [Release checks](docs/validation.md) | See which checks ran and reproduce a failed change. |
| Run several changes | [Release planner](docs/release.md) and [parallel builds](docs/parallel.md) | Separate independent changes and stop when inputs overlap. |
| Improve a slow build | [Research](docs/experiments.md) and [40 trials](docs/iterations.md) | Compare the original with a candidate on unseen data, including slow cases. |
| Check a release | [Delivery tracker](docs/pipeline.md) and [review queue](docs/dashboard.md) | Verify the actual merge revision, environment and outstanding reviews. |
| Try a real private change | [Pilot runbook](docs/runbook.md) and [implementation agent](docs/agent.md) | Approve scope, collect test evidence and inspect a draft before human review. |

## If you use Claude Code

In a trusted clone, run these commands in a terminal. Use fresh names for new runs.

```sh
python3 factory.py demo --out runs/hello-demo
python3 pipeline.py --demo --out reports/tour
claude
```

Inside Claude Code, try one line at a time.

```text
/factory-review runs/hello-demo
/factory-monitor reports/tour
/factory-design Preserve nonblank names and show Guest for blank names.
/factory-research Which CI check should run first?
```

To try `/factory-build demo hello-01`, first follow the [candidate lab](docs/claude-code.md#write-a-candidate-and-check-it) to reserve a fresh folder. Check its output separately in Docker. These commands use the interactive Claude session, with normal account charges or limits. No OpenAI key is needed. For an approved API-backed builder and reviewers, see the separate [Claude Code transport](docs/claude-transport.md).

## Run two changes side by side

In a Git clone, preview a workspace for a CSV export and an independent cost test. These commands create only the local report. They work without Herdr.

```sh
mkdir -p reports
python3 worktrees.py plan examples/worktrees.json --repo . > reports/worktrees.json
python3 herdr.py preview reports/worktrees.json
```

The layout has five tabs. **Research** compares approaches. **Build csv-export** and **Build cost-rounding** each use their own branch and working files. **Review** checks scope and tests. **Observe** follows the release. Use the [worktree instructions](docs/worktrees.md) to create the branches, then [open the reviewed layout](docs/herdr.md) or use normal terminal tabs. Starting shells launches no model or monitoring job. Git worktrees share repository metadata and permissions.

## Follow a push through deployment

```sh
python3 pipeline.py --demo --out reports/tour
# Use gh auth status first. Substitute your repository, branch and target environment.
python3 pipeline.py --repo OWNER/REPO --branch main --target production --watch 90 --cycles 20 --out reports/delivery
```

Open the output folder’s `index.html`. Pick a push, then **Open in separate tab** to pin the revision. Use `--pr 42` to follow a pull request through a squash or merge. The [tracker guide](docs/pipeline.md) explains direct commit selection, CI receipts and incomplete evidence. No service is started on installation.

![Delivery tracker showing six example revisions and the failing test for PR 219](docs/images/delivery-tracker.png)

## Explore the included reports

For a quick tour, open these local HTML files from the downloaded source. They contain only synthetic data. On GitHub, download them before opening.

- [Delivery tracker](examples/pipeline/demo.html) — follow each revision through checks, merge and deployment in a separate tab.
- [Review queue](examples/dashboard/demo.html) — rehearse a team handoff.
- [Interactive trial record](examples/iterations/report.html) — inspect all 40 schedule proposals and the fresh evaluations.

## What the rehearsal proves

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
| Verify an edit from a human or a different coding tool | `factory.py check` | Four local Docker runs on selected files. No provider or GitHub calls |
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

- [A controlled comparison with the Archon reference](docs/comparison.md) exposed an incomplete Unicode check. After improving the fixture both runners rejected six known faults and accepted two valid changes. The comparison concerns test design. It did not run a head-to-head trial of coding models.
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

## Design and maintenance

The [architecture research](docs/research.md) explains which ideas came from Archon, Ether, AutoRA and other approaches. These are references. None is a runtime dependency. See [suggested schedules](docs/schedules.md) for optional read-only jobs. To change the factory, run the tests and the deliberate failure exercise, review the new data boundary and have a second engineer reproduce the result.

## License

[MIT](LICENSE). Keep private plans, credentials and runtime evidence out of this repository.
