# Engineering Factory
Engineering Factory is an open-source toolkit for AI coding agents. **Our goal is to help teams develop software 10× faster**, from a clear idea to a verified improvement for users.

## What would we have to unlearn?
In 2026, prompt-driven development made typing faster: prompt each small change, write specs for agents, review code with agents. Same old cycle, quicker hands — high-level design (HLD), low-level design (LLD), meetings, waiting.

As models become more intelligent, we can go more hands-free — final control stays human. That needs a new software development cycle, not a faster old one. [Read the philosophy](https://www.linkedin.com/pulse/what-would-we-have-unlearn-build-software-10-faster-bhaskar-gupta-ynuoc/).

<p align="center">
  <a href="docs/tutorial.md"><img src="docs/images/old-new-cycle.svg" width="900" alt="The old cycle: HLD, LLD, code by hand or prompt one small change at a time, people review every line, release, done when shipped. The new 2027 cycle: feature and decision meetings lead to a goal card, agents try options, build, test and read the code, you check the proof, an agent follows the pipeline, done when its number held for a full day."></a>
</p>

## The new cycle (2027)
No HLD. No LLD. A **feature meeting** asks what a user should be able to do; a **decision meeting** happens only for a choice hard to undo or binding another team. Both lead to a **goal card**: what done means, what must stay true, and what would prove it wrong.

1. **Agents try options** in parallel, build, test, and read the code.
2. **You check the proof** — before and after, and the risk — and decide what ships.
3. **An agent follows the pipeline** to the last stage.
4. **Done** is when its number held for a full day, not when it shipped.

10× comes from parallel goals and zero waiting. Set up like a coordinator, not a typist: tmux panes or multiple desktops, one agent session per goal, a view of what is running, stuck, or waiting on your judgment. While one agent builds, you move the next goal.

[Try the guided lesson](docs/tutorial.md#the-lesson) · [Explore the approach](docs/pattern.md) · [Read the vision](docs/why.md#the-2027-vision)

## Get started
Engineering Factory provides eight agent skills for [Claude Code](docs/claude-code.md), [Codex](docs/codex.md) and [Kiro](docs/kiro.md). Start with `factory-goal` and describe the outcome you want. Ask for an investigation first, then request an implementation when you're ready.
<a name="try-it-in-two-minutes"></a>
<details>
<summary>Try the local check without an AI assistant</summary>

From the repository root, use Python 3.11 or later. The check uses the Python standard library and makes no model calls.

```sh
python3 tools/confirm.py examples/lab/plan.json
python3 tools/confirm.py examples/lab/plan.json examples/lab/pairs.csv
```

The first command previews the decision rule. The second checks the results against it. [Understand the output](docs/confirmation.md#try-the-two-commands) · [Try a demo in your browser](examples/welcome/README.md)

</details>
<a name="choose-your-setup"></a>
<a name="ask-your-agent-to-set-it-up"></a>
## Install
Claude plugin, two commands:

```sh
claude plugin marketplace add bhaskar4006/engineering-factory
claude plugin install engineering-factory@bhaskar4006-plugins
```

Skills then run namespaced, e.g. `/engineering-factory:factory-goal`. For Codex, Kiro, or a per-project install, paste into a normal chat in your project: "Use https://github.com/bhaskar4006/engineering-factory and read INSTALL.md. Install only the coordinator for my current assistant in this project. Preview the files, add only what's missing, stop on conflicts and verify. Leave my code and settings alone. Show me the first prompt." Setup needs Git and Python 3.11+ on macOS or Linux. [Full installer](INSTALL.md)

Open a fresh session in [Herdr](docs/herdr.md) or your usual terminal. Start with [the first prompt](docs/tutorial.md#2-give-the-coordinator-one-goal). If your goal spans projects, [give the assistant a map](docs/meta-repo.md).

## One goal, eight skills
Start with `factory-goal`; invoke the others only when they help. [What each one does](docs/tutorial.md#open-the-instructions)

| Skill | Job |
|---|---|
| `factory-goal` | Coordinate one goal: parallel research, counterexamples, evidence, then build on request |
| `factory-grill` | Ask the highest-impact unresolved question before design |
| `factory-map` | Explain one approved context packet and its coverage gaps |
| `factory-research` | Compare approaches; optional budget and stop rule |
| `factory-design` | Draft a reversible change from the goal and examples |
| `factory-build` | Propose a change and test from selected files |
| `factory-review` | Independent critique of saved evidence, only when asked |
| `factory-monitor` | Explain one saved deployment or health receipt |
<a name="adaptive-stopping"></a>
<a name="what-if-ai-had-to-show-its-work"></a>
<a name="take-it-to-a-real-project"></a>
## Guides
[Start: your first change](docs/tutorial.md) · [Review](docs/review.md) · [When to stop exploring](docs/iterations.md) · [Confirm a result](docs/confirmation.md) · [Parallel work](docs/parallel-work.md) · [Questions](docs/README.md#questions) · [Research](docs/README.md#research) · [All guides](docs/README.md)

Background: [What would we have to unlearn to build software 10× faster?](https://www.linkedin.com/pulse/what-would-we-have-unlearn-build-software-10-faster-bhaskar-gupta-ynuoc/) · [How AI can give software engineers more time for discovery](https://www.linkedin.com/pulse/how-ai-can-give-software-engineers-more-time-discovery-bhaskar-gupta-fvsac/). Built primarily with Codex, made specifically for Claude Code, also runs on Codex and Kiro. The plugin is Markdown skills and agents plus optional checkpoint hooks: no MCP server or install scripts, hooks run locally and stay silent unless a project opts in with a `.factory/` folder, and nothing is sent beyond your own session — no network, server, account, or telemetry.

[Examples](examples/README.md) · [Benchmarks](benchmarks/README.md) · [CLI reference](tools/README.md) · [Run the tests](tests/README.md) · [Contribute](.github/CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT license](LICENSE)

If this helped you find a missing test, star the repository to find it again.
