# Engineering Factory

**A simple workflow for building with AI.**

**Define the outcome → Research + Build → Observe**

Describe what should change and what must keep working. While tests run, look for a case that could break the fix.

- **[Research while you build.](docs/parallel-work.md)** Check a risky assumption in a separate folder while tests run.
- **[Catch a bad fix.](docs/junit.md)** See which tests broke even when the pass count stayed the same.
- **[Follow each push.](docs/pipeline.md)** Track a change through review, automated checks and deployment.
- **[Improve the next build.](docs/experiments.md)** Compare test schedules and verify the winner on fresh data.

## Try it in two minutes

Use a terminal with Git and Python 3.11+ on Linux or macOS. No AI account, cloud setup or extra packages needed.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 start.py
```

Open the printed page in a browser. Two fixes pass **three of four tests**. Which one broke something that used to work? Choose **Reveal the decision and final patch**. The proposals are scripted. The tests run on your machine.

**How many ideas should you test?** With ten trials, explore at least four options first. Choose **Try the secretary problem** to [replay 40 trials](docs/iterations.md) or [compare your own experiments](docs/iterations.md#record-your-own-results).

## Use it on your project

**[Use the pattern without installing anything](docs/pattern.md)** or [add three optional skills](docs/day-one.md) for [Claude Code](docs/claude-code.md), [Codex](docs/codex.md) or [Kiro](docs/kiro.md).

This is the most useful pattern I’ve found across different stacks.

The [supervised builder](docs/agent.md) can try up to three patches for a small Python change. It drops fixes that break earlier examples. People own merges and releases. No hooks or schedules are installed.

[Three-tab workflow](docs/parallel-work.md) · [All features](docs/tools.md) · [Java and AWS example](examples/java-sqs/README.md) · [Workflow image](docs/images/workflow.png) · [What we tested](docs/validation.md) · [Research and credits](docs/appendix.md) · [MIT](LICENSE)
