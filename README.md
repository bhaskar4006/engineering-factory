# Engineering Factory

**A simple workflow for building software with AI.**

Give AI a goal and selected project files. It can explore alternatives independently, challenge its best idea and propose changes in your project's language.

**Define the outcome → Research + Build → Observe**

## What’s different

- **[Let AI investigate.](docs/ai-research.md)** Start without a solution. Ask what could go wrong and how to test it.
- **[Build for your codebase.](docs/project-build.md)** Get a proposed patch in chat. Run your own tests. [Catch regressions hidden by a steady pass count.](docs/junit.md)
- **[Work in three tabs.](docs/parallel-work.md)** Build, research a risk while tests run and watch a release.
- **[Compare experiments.](docs/iterations.md)** In ten trials, explore at least four distinct ideas. Exclude retries. Retest the best on fresh examples. [Try 37 schedules.](docs/iterations.md#try-37-distinct-schedules)
- **[Follow each push.](docs/pipeline.md)** Pin a revision through review and deployment. [Check the customer outcome.](docs/canary.md)

<details>
<summary>See an example without installing anything</summary>

A simulated receipt update shows the correct tax. The target is 99% of checkout requests within 350 milliseconds. The previous version takes 260. The update takes 430.

**Pause the rollout and investigate.** Try `python3 canary.py demo`. The team controls releases.

</details>

## Try it in two minutes

The demo uses Git and Python 3.11+ on Linux or macOS. No AI account required.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 start.py
```

Open the page it prints. Show **Guest** for a blank name and preserve saved names. Choose **Reveal the decision and final patch**. Proposals are scripted. Tests run locally.

## Use it on your project

[Follow the pattern](docs/pattern.md) with your usual tools or [install optional skills](docs/day-one.md) for [Claude Code](docs/claude-code.md), [Codex](docs/codex.md) or [Kiro](docs/kiro.md). No hooks or schedules are installed.

[All features](docs/tools.md) · [Java and AWS](examples/java-sqs/README.md) · [Workflow image](docs/images/workflow.png) · [Evidence](docs/validation.md) · [Credits](docs/appendix.md) · [MIT](LICENSE)
