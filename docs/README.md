# Start here

Start with `factory-goal`. Describe the outcome you want and what must keep working. Leave the solution open.

Choose your starting point.

- [Try it here](../examples/welcome/README.md). Find the missing test in a two-minute exercise on GitHub.
- [Follow the first lesson](tutorial.md). Practice in a temporary folder, then check a simulated release.
- [Install the coordinator](../INSTALL.md). Begin with a read-only question in your own project.

If the goal spans projects, [give the assistant a map](meta-repo.md). For the reasoning behind the workflow, read [from intent to outcome](why.md).

[Walk through the workflow](tools.md) · [Try an experiment](iterations.md) · [Find a command](../tools/README.md) · [Run tests](../tests/README.md) · [Repository](../README.md)

## Follow one change

| In order | Do this | Move on when… |
|---|---|---|
| 1. Set up | [Open Herdr or your usual terminal](tutorial.md#1-set-up-your-terminal). Choose [Codex](codex.md), [Claude Code](claude-code.md) or [Kiro](kiro.md). | You know which project is open. |
| 2. Define the goal | [Ask the coordinator](tutorial.md#2-give-the-coordinator-one-goal). State the outcome and the promises the software must keep. | You have a success example and something to protect. |
| 3. Research and build | [Try the specialist skills](tutorial.md#4-choose-a-specialist-only-when-it-helps) or keep the one chat. | You can show what failed, the smallest change and the tests that ran. |
| 4. Decide | [Check the contract](contracts.md) if a mistake is costly. [Choose the reviewer](review.md). | The evidence meets the project’s rules. |
| 5. Observe | [Follow a push](pipeline.md) and [test the customer experience](canary.md). | You can identify the deployed revision and show the customer result. |

For your next project, choose [a new worktree](sessions.md) for an isolated change or [an existing project](day-one.md) to stay in your current folder. Use [the pattern with any harness](pattern.md) if you prefer plain prompts.

## Find a skill or agent

Start with `factory-goal` in one project. The other seven skills are separate choices. Select the diagram to open the instructions for each assistant.

<p align="center">
  <a href="tutorial.md#open-the-instructions"><img src="images/eight-skills.png" width="470" alt="One goal. Eight skills. A coordinator asks a researcher to find alternatives and a tester to find counterexamples. One editor tests the change. Choose Goal, Grill, Map, Research, Design, Build, Review or Monitor as needed."></a>
</p>

[Goal](tutorial.md#2-give-the-coordinator-one-goal) · [Grill](tutorial.md#3-ask-the-question-that-changes-the-design) · [Map](tutorial.md#map) · [Research](tutorial.md#research) · [Design](tutorial.md#design) · [Build](tutorial.md#build) · [Review](tutorial.md#review) · [Monitor](tutorial.md#monitor)

[All 24 skill definitions and agent roles](tutorial.md#open-the-instructions) · [Choose a workflow](tools.md) · [The math behind the workflow](math.md)

## Explore by topic

The rest is a reference. Open a topic when you need it.

<details>
<summary>Set up your team and run several projects</summary>

- [First change in your application](day-one.md) · [Installer and privacy](portable.md) · [Pair exercise](onboarding.md)
- [Herdr](herdr.md) · [Worktrees](worktrees.md) · [Project sessions](sessions.md) · [Two practice projects](parallel-work.md) · [Working in parallel](10x.md)
- [Optional CLI exercises](cli-lab.md) · [Installation checks](validation.md)

</details>

<details>
<summary>Understand the code and choose a design</summary>

- [One decision and its tests](pattern.md) · [Requirements across packages](spec.md) · [Change proposals in your language](project-build.md)
- [Meta-repository for agents](meta-repo.md) · [Dependency maps](architecture.md) · [Discover packages](discovery.md) · [Owners and consumers](catalog.md)
- [Release planning](release.md) · [Prepare a review from two commits](change.md)

</details>

<details>
<summary>Run experiments and check results</summary>

- [AI proposals](ai-research.md) · [Plan a budget in chat](portable.md#plan-an-experiment) · [Measure an improvement](math.md#did-the-team-really-save-time)
- [Run a search](iterations.md) · [Choose when to stop](iterations.md#try-adaptive-stopping-with-recall) · [Compare 40 settings](../benchmarks/recall/README.md#how-we-tuned-the-rule)
- [Test scheduling](experiments.md) · [Find failures sooner](lab.md) · [A supervised implementation agent](agent.md)
- [Formal verification](contracts.md) · [Compare named tests](junit.md) · [Review rules](review.md)

</details>

<details>
<summary>Operate the Factory and learn from releases</summary>

- [Supervised pilot](runbook.md) · [Parallel builds](parallel.md) · [Claude Code headless transport](claude-transport.md)
- [Delivery tracker](pipeline.md) · [Service checks](canary.md) · [Read a health receipt](canary.md#let-factory-monitor-explain-the-window) · [Review waiting time](dashboard.md)
- [Model costs](cost.md) · [Readiness](readiness.md) · [Manual retrospective](retrospective.md) · [Optional schedules](schedules.md)

</details>

<details>
<summary>Design and background</summary>

- [Design choices](why.md) · [The 2027 vision](why.md#the-2027-vision)
- [Related systems](research.md) · [Comparison](comparison.md) · [Agent design](agent-references.md) · [Specification research](spec-research.md) · [Acknowledgments](appendix.md)

</details>
