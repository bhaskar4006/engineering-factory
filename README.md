# Engineering Factory

**Give your AI assistant one goal. Let it explore ideas, test the change and show you the evidence.**

[**Start here**](docs/README.md) · [Ask AI to install](INSTALL.md) · [First lesson](docs/tutorial.md) · [Skills and agents](docs/tutorial.md#open-the-instructions)

<p align="center">
  <a href="docs/tutorial.md"><img src="docs/images/what-if-ai-tested-its-own-ideas.png" width="520" alt="What if AI tested its own ideas? One goal goes to a coordinator. A researcher and a tester investigate in parallel and bring back one result."></a>
</p>

## Choose your setup

The workflow works with **any coding harness**. A harness is the app or command line that gives an AI model access to your project and tools. Engineering Factory ships skills for [Codex](docs/codex.md), [Claude Code](docs/claude-code.md) and [Kiro](docs/kiro.md). With another assistant, [use the same prompts without installing skills](docs/tutorial.md#use-any-other-harness).

[**Herdr**](docs/herdr.md) is the preferred terminal for working on several projects. One tab per project is enough. You can use your existing terminal or editor too.

## Ask your agent to set it up

Open **your application** in Codex, Claude Code or Kiro. Paste this in a regular chat.

```text
Use https://github.com/bhaskar4006/engineering-factory and read INSTALL.md.
Install only the coordinator for my current assistant in this project.
Preview the files, add only what’s missing, stop on conflicts and verify.
Leave my code and settings alone. Show me the first prompt.
```

With local command and write access, the assistant can add the project files and check them. Reopen the project to try `$factory-goal` in Codex or `/factory-goal` in Claude Code or Kiro. Setup runs no goal on its own.

[Installation and verification](INSTALL.md) · [Reading map for agents](llms.txt) · [Map several repositories](docs/meta-repo.md)

## Try it in two minutes

Use Git and Python 3.11+ on macOS or Linux. For the checkout exercise, use Node.js 20+. Your own application can use any language.

```sh
git clone https://github.com/bhaskar4006/engineering-factory.git
cd engineering-factory
python3 -B practice.py --client codex
```

Replace `codex` with `claude` or `kiro` for your client. The command creates two disposable folders and prints a prompt for each. No model call runs during setup.

Open the printed **checkout** folder in your assistant. Send this in **chat**. In Claude Code or regular Kiro, change the first `$` to `/`.

```text
$factory-goal Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. Keep other coupons working. Add and run local tests.
```

**What to look for.** Two existing tests pass even with the bug. A new test should catch the second discount, then pass after the fix. Ask to see the failure, the change and the rerun. [Walk through the exercise](docs/tutorial.md#2-give-the-coordinator-one-goal).

## Take it to a real project

| Step | Your decision | What the Factory helps you do |
|---|---|---|
| Define | What should improve? What must keep working? | [Clarify the goal](docs/tutorial.md#3-ask-the-question-that-changes-the-design) and [map the affected code](docs/spec.md). |
| Coordinate | Which questions can be answered separately? | [Open one project session](docs/sessions.md). Where supported, two agents investigate and one coordinator can edit on request. |
| Research and build | Which idea survives the tests? | [Let AI propose alternatives](docs/ai-research.md), [budget experiments](docs/iterations.md) and [verify a critical rule](docs/contracts.md). |
| Review | What would make this unsafe to release? | [Compare named tests](docs/junit.md) and [route review by risk](docs/review.md). People decide what ships. |
| Observe | Did the change help customers? | [Track each push through deployment](docs/pipeline.md) while the monitor runs, then [check the customer journey](docs/canary.md). |

**Next project?** [Launch a new worktree](docs/sessions.md) or [add the coordinator to an existing folder](docs/day-one.md). To try all eight skills, open the [full Factory checkout](docs/tutorial.md#4-choose-a-specialist-only-when-it-helps). [Find every skill and agent](docs/tutorial.md#open-the-instructions).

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
