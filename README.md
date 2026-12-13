# Engineering Factory

**Build software with AI. Prove it works.**

Open-source tools to compare ideas, catch mistakes in AI-written code and check what reached users.

- **[Research while you build.](docs/10x.md)** Try two approaches in separate folders without mixing edits.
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

**How many ideas should you test?** With a budget of 10, the factory explores at least 4 before narrowing the search. Choose **Try the secretary problem** to [change the budget and replay 40 trials](docs/iterations.md).

## Use it on your project

**[Use the pattern without installing anything](docs/pattern.md)** or [add three optional skills](docs/day-one.md) for [Claude Code](docs/claude-code.md), [Codex](docs/codex.md) or [Kiro](docs/kiro.md).

The most useful pattern I found works with any stack. Start with a user outcome, challenge the fix and verify what shipped.

The [supervised builder](docs/agent.md) can try up to three patches for a small Python change. It drops fixes that break earlier examples. People own merges and releases. No hooks or schedules are installed.

[10× practice and multitasking](docs/10x.md) · [All features](docs/tools.md) · [Java and AWS example](examples/java-sqs/README.md) · [What we tested](docs/validation.md) · [Research and credits](docs/appendix.md) · [MIT](LICENSE)
