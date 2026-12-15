# Start here

Start with `factory-goal`. Describe the outcome you want and what must keep working. Leave the solution open.

Choose your starting point.

- [Try it here](../examples/welcome/README.md). Find the missing test in a two-minute exercise on GitHub.
- [Follow the first lesson](tutorial.md). Practice in a temporary folder, then check a simulated release.
- [Install the coordinator](../INSTALL.md). Begin with a read-only question in your own project.

If the goal spans projects, [give the assistant a map](meta-repo.md). For the reasoning behind the workflow, read [from intent to outcome](why.md).

[Walk through the workflow](tools.md) · [Try adaptive stopping](#adaptive-stopping) · [Find a command](../tools/README.md) · [Run tests](../tests/README.md) · [Repository](../README.md)

## Follow one change

| In order | Do this | Move on when… |
|---|---|---|
| 1. Set up | [Open Herdr or your usual terminal](tutorial.md#1-set-up-your-terminal). Choose [Codex](codex.md), [Claude Code](claude-code.md) or [Kiro](kiro.md). | You know which project is open. |
| 2. Define the goal | [Ask the coordinator](tutorial.md#2-give-the-coordinator-one-goal). State the outcome and the promises the software must keep. | You have a success example and something to protect. |
| 3. Research and build | [Compare options](#adaptive-stopping) when the design is open. Use [a specialist](tutorial.md#4-choose-a-specialist-only-when-it-helps) or keep the same chat. | You can show what failed, the smallest change and the tests that ran. |
| 4. Decide | [Check the contract](contracts.md) if a mistake is costly. [Choose the reviewer](review.md). | The evidence meets the project’s rules. |
| 5. Observe | [Follow a push](pipeline.md) and [test the customer experience](canary.md). | You can identify the deployed revision and show the customer result. |

For your next project, choose [a new worktree](sessions.md) for an isolated change or [an existing project](day-one.md) to stay in your current folder. Use [the pattern with any harness](pattern.md) if you prefer plain prompts.

## Adaptive stopping

For a clear fix, start with a failing test. When several designs are worth exploring, decide what counts as an improvement and how much effort you can spend. Try this in Codex. In Claude Code or Kiro, start with `/factory-goal`.

```text
$factory-goal Plan how to finish CI sooner while running every check. Budget 10 options. Stop after 3 misses.
```

The same request works with [`factory-research`](portable.md#plan-an-experiment). The skills plan the experiment. The budget alone starts no tests.

1. Explore four distinct options. The [37% checkpoint](math.md#what-changes-when-we-can-go-back) rounds up. Count repeat measurements separately.
2. Keep the best option that passes the required checks. After the checkpoint, each new option that fails to beat it counts as a miss. An improvement resets the count. If nothing qualifies, use the full budget and keep the baseline.
3. Stop after three consecutive misses or at ten trials. Check the chosen option on fresh cases. Keep the baseline if it fails.

If timings vary, [compare one finalist against the baseline](confirmation.md) on a fixed batch of fresh cases. The [research report](../benchmarks/evolution/README.md) shows why a large average gain can disappear on another project.

### What the experiment found

We tested 40 settings on 1,000 simulated scheduling problems. We chose one setting before comparing it with two familiar approaches on 2,000 new problems. Each trial tested a distinct way to schedule the same checks.

| Search plan | Average trials | Passed fresh checks |
|---|---:|---:|
| Use all 40 trials | 40.00 | 1,945 of 2,000 (97.25%) |
| Explore 15, then stop at the first improvement, up to 40 | 23.98 | 1,947 of 2,000 (97.35%) |
| Explore four, then stop after one miss, up to ten | 5.08 | 1,936 of 2,000 (96.80%) |

The shorter plan saved 78.8% of trials relative to the first-improvement plan. Its pass rate was 0.55 percentage points lower. Both the budget and the stopping rule changed. In 1,856 cases the short plan stopped at trial five, its first opportunity. The study measured search trials. Token costs and developer time remain unmeasured.

Use a longer wait when late improvements matter. [Try two stopping rules side by side](tutorial.md#compare-two-stopping-rules) or [read the methods and uncertainty intervals](../benchmarks/recall/README.md#how-we-tuned-the-rule).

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
- [Confirm one finalist](confirmation.md) · [When to stop measuring](math.md#why-wait-for-the-whole-batch) · [Replay the evidence](../benchmarks/evolution/README.md#reproduce-the-results)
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
