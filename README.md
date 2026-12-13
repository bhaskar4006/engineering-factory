# Engineering Factory

Turn a release plan into small issues, test a proposed change against an example the builder did not write, and open a **draft** pull request for a human. Start with one reversible Python change. Keep your internal work in your own environment.

**[First lab](docs/onboarding.md) · [Live runbook](docs/runbook.md) · [Release planner](docs/release.md) · [Queue dashboard](docs/dashboard.md) · [Experiment lab](docs/lab.md) · [Research](docs/research.md)**

## Try it in five minutes

Use Python 3.11+ on Linux or macOS. No package installation, key or network is needed after cloning for these commands. Review code before running it.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 factory.py demo
python3 release.py examples/release.json
mkdir -p reports
python3 dashboard.py --demo --output reports/queue.html
python3 lab.py demo
python3 -m unittest discover -v
```

The demo uses a fixed patch and simulated model decisions. It runs real Python tests in temporary directories on your computer. Open the printed folder for `change.diff` and `evidence.json`. The queue and team examples are synthetic. Open `reports/queue.html` in a browser.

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
| Locate waiting work | `dashboard.py` | Read-only GitHub snapshot, optionally omit titles |
| Test a faster feedback loop | `lab.py` | Measure or replay local checks and report a decision for discussion |

### How a live run works

1. A person chooses the outcome, writes a counterexample, scopes files and approves a design. The planner can create issues from a structured release file. A person applies `factory:ready`.
2. The factory reads the exact private branch and approved inputs. A human inspects the plan and passes its SHA-256 to authorize generation.
3. One tool-free model request returns full replacements for named source files. Docker runs regressions and a separately supplied acceptance check against both revisions. Two fresh model requests review behavior and operational risk. A failure stops the run.
4. A human reads the diff and review reasons. An explicit second approval permits a draft on a new branch. Full CI, independent human review, staging, release, rollback and closing issues remain with the service owner.

This is a **pilot for small changes**, with a Python runner and bounded file context. It does not provision a service, start a scheduler, deploy, merge, or grant permissions. Models can share blind spots. A green isolated check covers only the configured scenario. Treat the configuration and evidence directory as trusted operator files.

Keep credentials, actual plans, customer data, internal URLs, snapshots and sensitive diffs out of this public repository, its issues and its forks. Use approved private storage. Read the [runbook](docs/runbook.md) before handling any internal code.

## Design and maintenance

The [comparison](docs/research.md) explains which ideas came from Archon, Ether, AutoRA and other approaches. These are references. None is a runtime dependency. See [suggested schedules](docs/schedules.md) for optional read-only jobs. To change the factory, run the tests and the deliberate failure exercise, review the new data boundary and have a second engineer reproduce the result.
