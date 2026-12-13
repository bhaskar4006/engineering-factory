# Engineering Factory

**A simple workflow for building software with AI.**

A shopper applies a \$5 coupon to a \$30 order. The signal drops. They try again. The receipt should still say **\$25**. That one example gives a person and an AI assistant a shared goal, a test and a way to check the release.

**Define the goal → Research and build → Observe**

[Read the illustrated tutorial](docs/ideas.md) · [Use the pattern without skills](docs/pattern.md) · [Open the PDF](docs/engineering-factory.pdf)

## Start with one goal

[Set up your project](docs/day-one.md) or [try a disposable example](docs/parallel-work.md). Open one conversation in the project. In Codex, send

```text
$factory-goal Fix checkout so retrying a coupon keeps the total unchanged. Keep other coupons working. Add and run the local tests.
```

In Claude Code or regular Kiro use `/factory-goal` with the same request. For research only, ask “Could a retry apply a coupon twice? Investigate only.”

Where supported, the coordinator sends two read-only agents to trace the code and find a failure case. It tells you if it worked alone. One writer edits only on request. Look for the failing example, the change, the test results and what remains uncertain.

**Prefer a fresh worktree?** From this Factory checkout, preview `python3 -IB session.py ../shop --client codex` with a trusted project in place of `../shop`. Add `--open` to create the folder and start the client. [Client options](docs/sessions.md)

## Choose the next step

| What you need | How the Factory helps |
|---|---|
| Work on several projects | [One session per project](docs/sessions.md). Use [separate working folders](docs/worktrees.md) for independent changes to one repository. |
| Choose a design | [Map affected packages](docs/architecture.md), record the decision once and [let AI propose alternatives](docs/ai-research.md). |
| Decide how long to search | [Set a budget](docs/iterations.md) and reserve fresh tests. The [37% heuristic](docs/math.md#when-to-stop-looking) guides exploration. |
| Protect a critical rule | [Trace a counterexample](docs/contracts.md). Check the invariant, then test the real implementation. |
| Focus review time | [Compare named tests](docs/junit.md) and [route review by risk](docs/review.md). People decide what ships. |
| Check the release | [Follow each push](docs/pipeline.md) while the watch runs. [Verify the customer journey](docs/canary.md) on the deployed revision. |

## Try it in two minutes

[Compare three simulated outcomes](docs/math.md#how-to-check-a-speedup). A schedule that looked 8.07% faster became 5.08% slower when one assumption changed. The exercise shows how to read a median, a percentile and a confidence interval.

For the local tour, use Git and Python 3.11+ on Linux or macOS. Your application can use any language.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 start.py
```

[All workflows](docs/tools.md) · [Tests](docs/validation.md) · [Team costs](docs/cost.md) · [Images and posts](docs/figures.md) · [Sources](docs/appendix.md) · [MIT](LICENSE)
