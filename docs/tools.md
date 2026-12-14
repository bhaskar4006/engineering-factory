# Choose a workflow

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions) · [Python commands](../tools/README.md)

Start with [`factory-goal` in one project](day-one.md). A developer can investigate a retry, agree on the expected receipt, then ask for an implementation in the same chat. The assistant takes its scope from each request. You can also [use the pattern without skills](pattern.md).

| Example request after `factory-goal` | Workflow | What comes back |
|---|---|---|
| Could a network retry apply the same coupon twice? Investigate only. | Research | An explanation grounded in code and a test that could disprove it. |
| Plan how to finish CI sooner while running every check. Budget 10 options. Stop after 3 misses. | [Adaptive stopping](README.md#adaptive-stopping) | A plan for four broad options, a rule for keeping the best one and a fresh check. |
| Plan a receipt format change that keeps older clients working. | Plan | Affected callers, order of work and a way back. |
| Fix duplicate coupon use and run the local tests. | Implement | A focused change and actual test outcomes, or the reason work stopped. |
| Assess this reviewed local report in `reports/release.json`. Did the expected version reach staging? | Check a report | Deployment evidence, time of the observation and gaps in the customer check. |

For the last example, supply a real, approved project-relative report. The coordinator reads only that file. A saved report cannot show what is running now.

```mermaid
flowchart TD
  A[One project goal] --> B[Coordinator chooses a workflow]
  B --> C[Research the impact]
  B --> D[Find failure cases]
  C --> E[Combine findings]
  D --> E
  E --> F{Implementation requested?}
  F -->|Yes| G[One writer edits and tests]
  F -->|No| H[Report findings]
  G --> I[One result in this session]
  H --> I
```

Subagents run in parallel where supported. The coordinator reports any fallback. [See the feature map](images/goals.png) or [try two projects](parallel-work.md).

[Launch one worktree per project](sessions.md) or [install in an existing project](day-one.md). For a retry or competing updates, [check a critical rule](contracts.md) and replay a failing sequence. Ordinary edits can use their usual tests.

## Learn the pattern

For a first pass, [walk through the first exercise](tutorial.md). You can bring the [short version](pattern.md) to any codebase. Only open the deeper exercise that answers your question.

| Ask | Try |
|---|---|
| Can two valid requests produce a wrong total? | [Change the order of two requests](contracts.md#see-the-problem-in-a-minute). |
| Is 37 a required number of attempts? | [See how the 37% checkpoint works](math.md#what-can-a-software-team-borrow) and [try two stopping rules](tutorial.md#compare-two-stopping-rules). |
| Can a faster change still fail? | [Switch assumptions on the same 40 builds](math.md#why-did-the-same-change-make-builds-slower). |
| Who needs to see this change? | [Use the review guide](review.md#decide-where-a-peer-helps). |

## What can run automatically?

| Start it yourself | What it does | You decide |
|---|---|---|
| [Test scheduling options](iterations.md#try-37-distinct-schedules) | Compare distinct assignments on simulated builds and test one on fresh inputs. | Check if the same assumptions hold in your pipeline. |
| [Supervised Python exercise](agent.md) | For one small Python function, try up to three patches. Keep a change only if it passes more examples without losing earlier passes. | Inspect the diff and independent checks. Approve or stop. |
| [Research a build delay](experiments.md) | Compare test schedules against earlier builds. Check the best candidate on a separate set. | Repeat on a real build before changing your pipeline. |
| [Watch a release](pipeline.md) | Read GitHub checks and deployment records for each tracked push. | Confirm the running version and test the user journey. |

These tools leave your rules and skills alone. For a repeated problem, [review one improvement](retrospective.md) manually each month, or weekly during a short trial.

## Seven optional standalone skills

[Open the eight-skill diagram](images/eight-skills.png) to see how a coordinator can combine ideas from a researcher with counterexamples from a tester. Use the table below to pick a single skill when you already know what you need.

A skill is a set of instructions for your coding assistant. In Claude Code and Kiro type `/` before the name. In Codex type `$`. Use these directly for a narrower task. The coordinator does not invoke them in sequence.

| Your question | Skill | What to provide |
|---|---|---|
| What did we leave undecided? | `factory-grill` | Your goal. Answer the most important question before coding. |
| What approaches could work? | `factory-research` | Give AI a goal and optionally [up to three reviewed files](day-one.md#research-a-specific-file). It [explores and challenges an idea](ai-research.md). |
| What should change? | `factory-design` | The decision, one example and what must keep working. |
| Who uses this package? | `factory-map` | A reviewed [context file](spec.md) in `reports/ticket`. |
| How would this look in the project’s language? | `factory-build` | Use [`files … -- GOAL`](project-build.md) for a proposed change and test in chat. |
| What did our checks miss? | `factory-review` | In a fresh independent chat, a saved [diff and evidence](cli-lab.md#request-an-independent-critique). Optional, human-requested only. |
| Follow a release | `factory-monitor` | Read a [delivery snapshot](pipeline.md), a batch summary or a [service receipt](canary.md#let-factory-monitor-explain-the-window). Choose one per request. |

The [installer](portable.md) copies the first three by default. Choose `--goal-only` for just the coordinator or `--with-goal` to add it to the planning skills. The optional `--with-build` adds chat proposals. The full Factory checkout contains all eight commands. See the [Claude Code](claude-code.md), [Codex](codex.md) and [Kiro](kiro.md) instructions for differences.

## When work gets larger

| Decision | Open when needed |
|---|---|
| Change a shared contract | [Check callers](architecture.md), [discover packages](discovery.md) or build a [catalog](catalog.md). |
| Run two changes at once | [Start separate sessions](parallel-work.md) or [order the issues](release.md). Use [separate working folders](worktrees.md) with ordinary terminals or [Herdr tabs](herdr.md). |
| Prove the change | [Compare commits](change.md), [compare JUnit tests](junit.md) and [choose a reviewer](review.md). |
| Follow a release | Start a [delivery watch](pipeline.md). [Check the service](canary.md) after deployment. |
| Study a bottleneck | [Test a hypothesis](experiments.md), [inspect 40 trials](iterations.md) or [measure a workflow](lab.md). |
| Run a supervised Python pilot | [Read the runbook](runbook.md) before [one builder](agent.md) or [parallel workers](parallel.md). Draft publication requires a separate decision. |
| Decide whether to expand | Check [usage](cost.md), [readiness](readiness.md), [review waits](dashboard.md) and [monthly learning](retrospective.md). |

[Why these choices](why.md) · [Verify the installation](validation.md) · [Optional schedules](schedules.md) · [Sources](appendix.md)
