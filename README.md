<p align="center">
  <a href="docs/tutorial.md"><img src="docs/images/what-if-ai-tested-its-own-ideas.png" width="880" alt="Engineering Factory. What if AI tested its own ideas? One of several paths loops back for a test and reaches a check mark."></a>
</p>

Give your coding assistant one goal. Let it propose solutions, find a test that could prove them wrong and improve the strongest idea. You decide when it can edit and what ships.

[Start here](docs/README.md) · [Ask AI to install](INSTALL.md) · [First lesson](docs/tutorial.md) · [The math](#what-if-ai-had-to-show-its-work) · [Eight skills](#one-goal-eight-skills) · [Parallel projects](docs/parallel-work.md)

## What if AI had to show its work?

The [automated research loop](docs/ai-research.md#run-a-separate-experiment-automatically) lets AI revise a proposal while a separate evaluator keeps the scoring rule fixed. Choose the checks that fit your change.

| Ask this first | Fundamentals | Try it in the Factory |
|---|---|---|
| How many ideas should AI try? | [Optimal stopping and the 37% rule](docs/math.md#how-many-ideas-are-enough) | Borrow `1/e ≈ 37%` from the secretary problem. Explore first, then refine. No fixed count guarantees convergence. |
| Did the change really help? | [Holdout testing, paired comparisons and the median](docs/math.md#did-the-team-really-save-time) | Give both versions the same fresh cases. Measure the typical difference. |
| When would the winner lose? | [Sensitivity analysis](docs/math.md#why-did-the-same-change-make-builds-slower) | Change one assumption and check who ends up waiting longer. |
| What must never break? | [Invariants, idempotence and formal verification](docs/math.md#what-must-stay-true-on-a-retry) | Check every reachable state of a small model for a double discount. Test the real code too. |
| Where does a person need to step in? | [Risk-based review](docs/math.md#who-should-review-the-change) | Bring an independent reviewer into high-impact or uncertain changes. |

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

Start with the coordinator. Where the harness supports parallel agents, one investigates options while another looks for a case that would break them. The coordinator brings the evidence together and makes an edit only if you asked for one. If it works alone, it should say so.

<p align="center">
  <a href="docs/tutorial.md#open-the-instructions"><img src="docs/images/eight-skills.png" width="470" alt="One goal. Eight skills. A coordinator asks a researcher to find alternatives and a tester to find counterexamples. One editor tests the change. Choose Goal, Grill, Map, Research, Design, Build, Review or Monitor as needed."></a>
</p>

The full checkout includes the coordinator and seven skills you can call separately. Choose the one that answers your question. A coordinator-only install is enough to start.

[Try two projects in parallel](docs/parallel-work.md) · [Choose a skill](docs/tools.md#seven-optional-standalone-skills) · [Open the diagram](docs/images/eight-skills.png)

## Try it in two minutes

Use Git and Python 3.11+ on macOS or Linux. For the checkout exercise, use Node.js 20+. Your own application can use any language.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 -B practice.py --client codex
```

Replace `codex` with `claude` or `kiro` for your client. The command creates two disposable folders and prints a prompt for each. No model call runs during setup.

Open the printed checkout folder in your assistant. Send this in chat. In Claude Code or regular Kiro, change the first `$` to `/`.

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

Two existing tests pass even with the bug. A new test should catch the second discount, then pass after the fix. Ask to see the failure, the change and the rerun. [Walk through the exercise](docs/tutorial.md#2-give-the-coordinator-one-goal).

## Take it to a real project

| Step | Your decision | What the Factory helps you do |
|---|---|---|
| Define | What should improve? What must keep working? | [Clarify the goal](docs/tutorial.md#3-ask-the-question-that-changes-the-design) and [map the affected code](docs/spec.md). |
| Coordinate | Which questions can be answered separately? | [Open one project session](docs/sessions.md). Where supported, two agents investigate and one coordinator can edit on request. |
| Research and build | Which idea survives the tests? | [Let AI propose alternatives](docs/ai-research.md), [budget experiments](docs/iterations.md) and [verify a critical rule](docs/contracts.md). |
| Review | What would make this unsafe to release? | [Compare named tests](docs/junit.md) and [route review by risk](docs/review.md). People decide what ships. |
| Observe | Did the change help customers? | [Track each push through deployment](docs/pipeline.md) while the monitor runs, then [check the customer journey](docs/canary.md). |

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
