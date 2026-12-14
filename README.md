<p align="center">
  <a href="docs/tutorial.md"><img src="docs/images/what-if-ai-tested-its-own-ideas.png" width="880" alt="Engineering Factory. What if AI tested its own ideas? One of several paths loops back for a test and reaches a check mark."></a>
</p>

Every engineering team has a few ideas saved for a quiet afternoon. The afternoon rarely comes.

Software engineering has always been a journey of curiosity. We imagine possibilities, experiment, learn from failures and gradually discover better ways of building things.

AI has made writing code remarkably faster. Imagine extending that same capability to the entire journey of discovery.

It begins with [`factory-goal`](docs/tutorial.md#2-give-the-coordinator-one-goal).

A developer describes an intention, the desired outcome and the promises the software must keep. The solution is deliberately left open.

[Start here](docs/README.md) · [Ask AI to install](INSTALL.md) · [First lesson](docs/tutorial.md) · [The math](docs/math.md) · [Eight skills](#one-goal-eight-skills) · [Parallel projects](docs/parallel-work.md)

<a name="what-if-ai-had-to-show-its-work"></a>

## From intent to outcome

With the goal clear, AI can propose several approaches and test the assumptions behind them. When your assistant supports parallel agents, one can explore alternatives while another looks for ways they might fail.

The [37% rule](docs/math.md#how-many-ideas-are-enough) helps set aside time for exploration before refining a promising idea. It draws on optimal stopping in the secretary problem. No fixed number of attempts guarantees convergence.

In the [automated research loop](docs/ai-research.md#run-a-separate-experiment-automatically), AI can revise a proposal while a separate evaluator keeps the scoring rule fixed. [Paired comparisons](docs/math.md#did-the-team-really-save-time) give each approach the same work. Holdout testing saves fresh cases for the final check.

The median describes a typical result. Variance measures how much results differ across runs. [Sensitivity analysis](docs/math.md#why-did-the-same-change-make-builds-slower) reveals when a different assumption would change the decision.

Keep a short note about what you learned. For a critical promise, [formal verification](docs/contracts.md) can check whether it holds throughout a model. [Risk-based review](docs/review.md) helps people focus on changes with the greatest consequences.

The experiment continues after release. A [read-only tracker](docs/pipeline.md) follows a change through deployment. [`factory-monitor`](docs/tutorial.md#monitor) explains a saved report so you can compare the [observed outcome](docs/canary.md) with your original goal. Today, people decide what ships.

The [2027 vision](docs/why.md#the-2027-vision) is more time for discovery. People set the intent and the limits. Within those limits, AI explores designs, develops and validates the software, deploys through approved pipelines and monitors whether the change helped.

[Try the six-test puzzle](docs/math.md#which-machine-finishes-last) · [Run a search](docs/iterations.md) · [Use the pattern without the tools](docs/pattern.md)

## Choose your setup

A coding harness connects AI to your project and tools. You can use this workflow with any harness. Engineering Factory ships skills for [Codex](docs/codex.md), [Claude Code](docs/claude-code.md) and [Kiro](docs/kiro.md). With another assistant, [use the same prompts without installing skills](docs/tutorial.md#use-any-other-harness).

[Herdr](docs/herdr.md) is the preferred terminal for working on several projects. Use one session per project. You can use your existing terminal or editor too.

## Ask your agent to set it up

Open your application in Codex, Claude Code or Kiro. Paste this in a regular chat.

```text
Use https://github.com/bhaskar4006/engineering-factory and read INSTALL.md.
Install only the coordinator for my current assistant in this project.
Preview the files, add only what’s missing, stop on conflicts and verify.
Leave my code and settings alone. Show me the first prompt.
```

With local command and write access, the assistant can add the project files and check them. Reopen the project to try `$factory-goal` in Codex or `/factory-goal` in Claude Code or Kiro. Setup runs no goal on its own.

[Installation and verification](INSTALL.md) · [Reading map for agents](llms.txt) · [Map several repositories](docs/meta-repo.md)

## One goal, eight skills

The coordinator brings both investigations back to one conversation. It edits only when you ask it to implement a change. If it works alone, it should say so.

<p align="center">
  <a href="docs/tutorial.md#open-the-instructions"><img src="docs/images/eight-skills.png" width="470" alt="One goal. Eight skills. A coordinator asks a researcher to find alternatives and a tester to find counterexamples. One editor tests the change. Choose Goal, Grill, Map, Research, Design, Build, Review or Monitor as needed."></a>
</p>

A coordinator-only install is enough to start. The full checkout includes seven more skills. Choose one when you need it. The coordinator never invokes them automatically.

[Try two projects in parallel](docs/parallel-work.md) · [Choose a skill](docs/tools.md#seven-optional-standalone-skills) · [Open the diagram](docs/images/eight-skills.png)

## Try it in two minutes

Use Git and Python 3.11+ on macOS or Linux. For the checkout exercise, use Node.js 20+. Your own application can use any language.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 -B practice.py --client codex
```

Replace `codex` with `claude` or `kiro` for your client. The command creates two disposable folders and prints a prompt for each. No model call runs during setup.

Follow the [guided exercise](docs/tutorial.md#2-give-the-coordinator-one-goal) or use the practice prompt below.

<details>
<summary>Show the optional practice prompt</summary>

Open the printed checkout folder in your assistant. Send this in chat. In Claude Code or regular Kiro, change the first `$` to `/`.

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

Two existing tests pass even with the bug. A new test should catch the second discount, then pass after the fix. Ask to see the failure, the change and the rerun.

</details>

## Take it to a real project

| Step | Your decision | What the Factory helps you do |
|---|---|---|
| Define | Name the outcome and a promise to keep. | [Clarify the goal](docs/tutorial.md#3-ask-the-question-that-changes-the-design) and [map the affected code](docs/spec.md). |
| Coordinate | Pick independent investigations. | [Open one project session](docs/sessions.md). Where supported, two agents investigate and one coordinator can edit on request. |
| Research and build | Set the tests before choosing a design. | [Let AI propose alternatives](docs/ai-research.md), [budget experiments](docs/iterations.md) and [verify a critical rule](docs/contracts.md). |
| Review | Identify what could make a release unsafe. | [Compare named tests](docs/junit.md) and [route review by risk](docs/review.md). |
| Observe | Check what improved for customers. | [Track each push through deployment](docs/pipeline.md) while the monitor runs, then [check the customer journey](docs/canary.md). |

For a second project, [launch a new worktree](docs/sessions.md) or [add the coordinator to an existing folder](docs/day-one.md).

## Where to find things

Start with the [first lesson](docs/tutorial.md). For an existing project, use the [installer](INSTALL.md). These are the main commands you can run from the repository root.

| Your goal | Start with |
|---|---|
| Learn in a disposable project | [practice.py](practice.py) or the [offline tour](start.py) |
| Add skills or start a project session | [skills.py](skills.py) · [session.py](session.py) |
| Try the supervised build or verify a critical rule | [factory.py](factory.py) · [contract.py](contract.py) |
| Check your installation | [verify.py](verify.py) · [Test guide](tests/README.md) |

Find specialist commands in [tools/](tools/README.md), setup and walkthroughs in [docs/](docs/README.md), sample projects in [examples/](examples/README.md) and measurements in [benchmarks/](benchmarks/README.md).

[Documentation index](docs/README.md) · [The math](docs/math.md) · [Verify your installation](docs/validation.md) · [References](docs/appendix.md) · [MIT](LICENSE)
