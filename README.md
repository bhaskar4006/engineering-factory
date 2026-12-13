# Engineering Factory

**A simple workflow for building software with AI.**

Decide what to build, compare ideas in parallel and check what changed for customers.

**Define the outcome → Research + Build → Observe**

## What’s different

This open-source toolkit helps you compare ideas, test fixes and check releases against one customer goal.

- **[Work in three tabs.](docs/parallel-work.md)** Build, investigate a risk while tests run and follow the release.
- **[Compare experiments.](docs/iterations.md#record-your-own-results)** With ten trials, explore at least four distinct ideas. Exclude retries. Retest the best on fresh examples. [Why 37%?](docs/iterations.md#compare-with-the-secretary-problem)
- **[Refine a small Python fix.](docs/agent.md)** Try up to three patches. Discard those that break earlier examples.
- **[Catch hidden failures.](docs/junit.md)** See which tests broke despite an unchanged pass count.
- **[Follow each push.](docs/pipeline.md)** Track review and deployment. [Check how the exact release performed](docs/canary.md).
- **[Improve the build.](docs/experiments.md)** Compare test schedules without dropping checks.

<details>
<summary>See an example without installing anything</summary>

A simulated receipt update shows the correct tax. The target is 99% of checkout requests within 350 milliseconds. The previous version takes 260. The update takes 430.

**I’d pause the rollout.** Try `python3 canary.py demo`. The team controls releases.

</details>

## Try it in two minutes

Use Git and Python 3.11+ on Linux or macOS. No AI account required.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 start.py
```

Open the page it prints. Can you show **Guest** for a blank name without changing saved names? Choose **Reveal the decision and final patch**. The proposals are scripted. Tests run locally.

## Use it on your project

This is the most useful [pattern](docs/pattern.md) I’ve found across stacks. [Optional skills](docs/day-one.md) support [Claude Code](docs/claude-code.md), [Codex](docs/codex.md) and [Kiro](docs/kiro.md). No hooks or schedules are installed.

[All features](docs/tools.md) · [Java and AWS](examples/java-sqs/README.md) · [Workflow image](docs/images/workflow.png) · [Evidence](docs/validation.md) · [Credits](docs/appendix.md) · [MIT](LICENSE)
