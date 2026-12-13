# Engineering Factory

Turn a release plan into small issues, test a proposed change against an example the builder did not write, and open a **draft** pull request for a human. Start with one reversible Python change. Keep your internal work in your own environment.

**[Agent](docs/agent.md) · [Parallel work](docs/parallel.md) · [Program review](docs/portfolio.md) · [40-round trial](docs/iterations.md) · [Cost](docs/cost.md) · [Autonomy gates](docs/readiness.md)**

**[First lab](docs/onboarding.md) · [Live runbook](docs/runbook.md) · [Release planner](docs/release.md) · [Queue dashboard](docs/dashboard.md) · [Experiment lab](docs/lab.md) · [Research](docs/research.md)**

## Explore the included reports

For a quick tour, open these local HTML files from the downloaded source. They contain only synthetic data. On GitHub, download them before opening.

- [Program and value dashboard](examples/portfolio/demo.html) — filter work, look for unaligned requests and adjust benefit assumptions.
- [Review queue](examples/dashboard/demo.html) — rehearse a team handoff.
- [Interactive trial record](examples/iterations/report.html) — inspect all 40 schedule proposals and the fresh evaluations.

## Try it in five minutes

Open the extracted directory or your clone. Use Python 3.11+ on Linux or macOS. The rehearsal uses only the standard library. It needs no credentials, network access or Docker. Review the code before running it.

```sh
python3 start.py
```

Open the printed `index.html` path. Explore the program dashboard, review a proposed fix and see a rejected implementation. The rehearsal runs two separate feature fixtures and a research job concurrently. It uses real local tests, fixed candidate code, simulated reviews and synthetic data. It cannot publish. The exercises illustrate different stages and do not describe a single real release.

To explore the individual commands in more detail:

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

For `factory.py demo`, open the printed folder for `change.diff` and `evidence.json`. The queue and team examples are synthetic. Open `reports/queue.html` in a browser.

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
| Generate a candidate for an approved issue | `factory.py plan`, then `build` | Read GitHub, submit scoped data to OpenAI, write local evidence |
| Get a change into the review queue | `factory.py draft` | Revalidate the inputs, run checks again, create a branch and draft PR |
| Iterate against an approved function design | [agent.py](docs/agent.md) | Up to three proposals, followed by separate tests and reviews. No remote writes |
| Run independent approved builds | [parallel.py](docs/parallel.md) | Check conflicts, isolate outputs and cap concurrent work and model requests |
| Connect features, experiments, owners and outcomes | [portfolio.py](docs/portfolio.md) | Local HTML with optional [read-only GitHub evidence](docs/signals.md) |
| Test a numerical optimization | [research.py](docs/experiments.md), [iterate.py](docs/iterations.md) | Offline solver comparison and adaptive 40-trial search. Optional paid proposals in research.py |
| Review costs and evidence for autonomy | [cost.py](docs/cost.md), [readiness.py](docs/readiness.md) | Reconcile recorded usage, flag missing data and test agreed promotion criteria |
| Locate waiting work | `dashboard.py` | Read-only GitHub snapshot, optionally omit titles |
| Test a faster feedback loop | `lab.py` | Measure or replay local checks and report a decision for discussion |

### How a live run works

1. A person chooses the outcome, writes a counterexample, scopes files and approves a design. The planner can create issues from a structured release file. A person applies `factory:ready`.
2. The factory reads the exact private branch and approved inputs. A human inspects the plan and passes its SHA-256 to authorize generation.
3. After confirming the baseline, one tool-free model request returns full replacements for named source files. Docker runs regressions and a separately supplied acceptance check against both revisions. Two fresh model requests review behavior and operational risk. A failure stops the run.
4. A human reads the diff and review reasons. An explicit second approval permits a draft on a new branch. Full CI, independent human review, staging, release, rollback and closing issues remain with the service owner.

This is a **pilot for small changes**, with a Python runner and bounded file context. It does not provision a service, start a scheduler, deploy, merge, or grant permissions. Models can share blind spots. A green isolated check covers only the configured scenario. Treat the configuration and evidence directory as trusted operator files.

Keep credentials, actual plans, customer data, internal URLs, snapshots and sensitive diffs out of this public repository, its issues and its forks. Use approved private storage. Read the [runbook](docs/runbook.md) before handling any internal code.

## Evidence and limits

- [A controlled comparison with the Archon reference](docs/comparison.md) exposed an incomplete Unicode check. After improving the fixture both runners rejected six known faults and accepted two valid changes. The comparison concerns test design. It did not run a head-to-head trial of coding models.
- [Agent design choices](docs/agent-references.md) explain when to use a specialist tool and how the design gate and experiment loop draw on Helmick and Karpathy.
- [The 40-round ledger](examples/iterations/ci/rounds.csv) records the selected and rejected strategies. The strongest candidate regressed under accurate estimates. Read the [sensitivity analysis](docs/iterations.md) before considering a shadow trial.
- For large projects use approved CI, your existing human review and the release process for the whole service. A small fixture cannot predict a team's savings, defect rate or staffing needs.

## Design and maintenance

The [comparison](docs/research.md) explains which ideas came from Archon, Ether, AutoRA and other approaches. These are references. None is a runtime dependency. See [suggested schedules](docs/schedules.md) for optional read-only jobs. To change the factory, run the tests and the deliberate failure exercise, review the new data boundary and have a second engineer reproduce the result.
