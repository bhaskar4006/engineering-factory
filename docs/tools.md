# From a question to a release

[Use the pattern without any skills](pattern.md) or choose the one step that will change your next decision. A routine fix might need only the failing example and your project's usual tests.

```mermaid
flowchart TD
  A[Pick one behavior] --> B{Any doubts?}
  B -->|Yes| C[Ask or test]
  B -->|No| D[Change one thing]
  C --> D
  D --> E[Test the fix and a case to preserve]
  E --> F[Review the whole change]
  F --> G[Verify the release and user outcome]
```

## What can run automatically?

| Start it yourself | What it does | You decide |
|---|---|---|
| [Try 37 schedules](iterations.md#try-37-distinct-schedules) | Compare 37 distinct assignments on simulated builds and test one on fresh inputs. | Check if the same assumptions hold in your pipeline. |
| [Supervised Python exercise](agent.md) | For one small Python function, try up to three patches. Keep a change only if it passes more examples without losing earlier passes. | Inspect the diff and independent checks. Approve or stop. |
| [Research a build delay](experiments.md) | Compare test schedules against earlier builds. Check the best candidate on a separate set. | Repeat on a real build before changing your pipeline. |
| [Watch a release](pipeline.md) | Read GitHub checks and deployment records for each tracked push. | Confirm the running version and test the user journey. |

These tools leave your rules and skills alone. For a repeated problem, [review one improvement](retrospective.md) manually each month, or weekly during a short trial.

## Choose one command

A skill is a set of instructions for your coding assistant. In Claude Code and Kiro type `/` before the name. In Codex type `$`. Ask for one skill at a time. Nothing here requires a chain of model calls.

| Your question | Skill | What to provide |
|---|---|---|
| What did we leave undecided? | `factory-grill` | Your goal. Answer the most important question before coding. |
| What approaches could work? | `factory-research` | Give AI a goal and optionally [up to three reviewed files](day-one.md#research-a-specific-file). It [explores and challenges an idea](ai-research.md). |
| What should change? | `factory-design` | The decision, one example and what must keep working. |
| Who uses this package? | `factory-map` | A reviewed [context file](spec.md) in `reports/ticket`. |
| How would this look in the project’s language? | `factory-build` | Use [`files … -- GOAL`](project-build.md) for a proposed change and test in chat. |
| What did our checks miss? | `factory-review` | In a fresh independent chat, a saved [diff and evidence](cli-lab.md#request-an-independent-critique). Optional, human-requested only. |
| Did it ship? | `factory-monitor` | A [saved delivery report](pipeline.md). It explains that snapshot once. |

The [project installer](day-one.md) copies the first three by default. Add `--with-build` for project proposals. All seven are available in this Factory checkout. See the [Claude Code](claude-code.md), [Codex](codex.md) and [Kiro](kiro.md) instructions for differences.

## When work gets larger

| Decision | Open when needed |
|---|---|
| Change a shared contract | [Check callers](architecture.md), [discover packages](discovery.md) or build a [catalog](catalog.md). |
| Run two changes at once | [Try three tabs](parallel-work.md) or [order the issues](release.md). Use [separate working folders](worktrees.md) with ordinary terminals or [Herdr tabs](herdr.md). |
| Prove the change | [Compare commits](change.md), [compare JUnit tests](junit.md) and [choose a reviewer](review.md). |
| Follow a release | [Track a push](pipeline.md) in a separate tab. [Check the service](canary.md) after deployment. |
| Study a bottleneck | [Test a hypothesis](experiments.md), [inspect 40 trials](iterations.md) or [measure a workflow](lab.md). |
| Run a supervised Python pilot | [Read the runbook](runbook.md) before [one builder](agent.md) or [parallel workers](parallel.md). Draft publication requires a separate decision. |
| Decide whether to expand | Check [usage](cost.md), [readiness](readiness.md), [review waits](dashboard.md) and [monthly learning](retrospective.md). |

[Why these choices](why.md) · [Verify the installation](validation.md) · [Optional schedules](schedules.md) · [Sources](appendix.md)
