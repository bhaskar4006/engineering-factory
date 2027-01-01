<p align="center">
  <a href="docs/tutorial.md"><img src="docs/images/what-if-ai-tested-its-own-ideas.png" width="690" alt="Engineering Factory. What if AI tested its own ideas? One of several paths loops back for a test and reaches a check mark."></a>
</p>

# Engineering Factory

Eight agent skills for [Claude Code](docs/claude-code.md), [Codex](docs/codex.md) and [Kiro](docs/kiro.md). Give AI one goal. It compares designs, looks for ways they could fail and shows you the evidence. You decide what to build.

**What happens if the app retries?** A shopper applies a \$5 coupon to a \$30 cart. The reply gets lost, so the app sends the same request again. Both [checkout tests](examples/sessions/checkout/coupon.test.mjs) pass. What did they miss?

<details>
<summary>See why the coupon ID matters</summary>

Start each row with the same \$25 cart after the first discount.

| Next request | [Current code](examples/sessions/checkout/coupon.mjs) | Expected total |
|---|---:|---:|
| Retry the same coupon | \$20 | \$25 |
| Apply a different valid \$5 coupon | \$20 | \$20 |

Blocking every second discount would fix the first row and break the second. Ask one agent to trace the calculation and another to find a test that catches that mistake. Check both cases before accepting a fix.

[Try the checkout lesson](docs/tutorial.md#the-lesson) · [Use this approach in your own project](docs/pattern.md)

</details>

## First step: two commands, no AI, no set-up

Clone the repository and run these from its root. Python 3.11+ only; nothing is installed and no model is called.

```sh
python3 tools/confirm.py examples/lab/plan.json
python3 tools/confirm.py examples/lab/plan.json examples/lab/pairs.csv
```

The first previews a frozen decision rule: 12 of 16 paired cases must gain over 3%, and after 5 misses the baseline stays. The second judges 16 results against that plan and prints `DISCUSS` — exactly 12 cleared 3%, median gain 4.83%, worst case −2.63%. DISCUSS is not "ship it": the numbers cleared the bar set before seeing them, so now check the pairs were fresh and independent. [How confirmation works](docs/confirmation.md) · [Demo without installing](examples/welcome/README.md)

<a name="try-it-in-two-minutes"></a>
<a name="choose-your-setup"></a>
<a name="ask-your-agent-to-set-it-up"></a>

## Install

Claude plugin, two commands:

```sh
claude plugin marketplace add bhaskar4006/engineering-factory
claude plugin install engineering-factory@bhaskar4006-plugins
```

Skills then run namespaced, e.g. `/engineering-factory:factory-goal`. For Codex, Kiro, or a per-project install, paste into a normal chat in your project: "Use https://github.com/bhaskar4006/engineering-factory and read INSTALL.md. Install only the coordinator for my current assistant in this project. Preview the files, add only what's missing, stop on conflicts and verify. Leave my code and settings alone. Show me the first prompt." Setup needs Git and Python 3.11+ on macOS or Linux. [Full installer](INSTALL.md)

First request, in Herdr or your usual terminal, fresh session (`$` in Codex, `/` elsewhere) — or point it read-only at one test in your own project. Goal spans projects? [Give the assistant a map](docs/meta-repo.md).

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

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

Background: [How AI can give software engineers more time for discovery](https://www.linkedin.com/pulse/how-ai-can-give-software-engineers-more-time-discovery-bhaskar-gupta-fvsac/). Built primarily with Codex, made specifically for Claude Code, also runs on Codex and Kiro. The plugin is Markdown skills and agents plus optional checkpoint hooks: no MCP server or install scripts, hooks run locally and stay silent unless a project opts in with a `.factory/` folder, and nothing is sent beyond your own session — no network, server, account, or telemetry.

[Examples](examples/README.md) · [Benchmarks](benchmarks/README.md) · [CLI reference](tools/README.md) · [Run the tests](tests/README.md) · [Contribute](.github/CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT license](LICENSE)

If this helped you find a missing test, star the repository to find it again.

