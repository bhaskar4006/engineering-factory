# Give AI a goal to investigate

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

An engineer sees one test machine sitting idle while another is still busy. The intent is simple. Finish sooner with the same machines and keep every check. Several designs could work, so give the assistant the observation and leave the solution open.

The research skill proposes an approach from the evidence you share, looks for a way to break it and revises it once if needed. It suggests a test for your codebase. A developer runs that test. The [automated experiment](#run-a-separate-experiment-automatically) is a separate option for comparing build schedules.

In Claude Code or Kiro, start with `/factory-research`. In Codex use `$factory-research`. Try “Six independent checks run in order. Explore ways to finish sooner on two workers while keeping all six.” With only that prompt, the assistant uses just your words.

## Go from an idea to evidence

Use [the project coordinator](day-one.md) when you want two independent investigations in one session. The standalone research skill below gives a proposal in chat. Both approaches start with a goal. You can leave the solution open.

| Decision | Example |
|---|---|
| State the goal and constraint | Finish the same checks sooner with the same machines. |
| Ask for a hypothesis | Could doing the longest checks first keep every machine busy? |
| Pick a baseline and a way to disprove the idea | Replay the current schedule. Reject any option that drops a test or exceeds the agreed slowdown limit. |
| Use feedback once | Show only the training results. Ask for a revised proposal that addresses the worst case. |
| Check on a holdout | Score the selected proposal once on fresh inputs. Record a failed check even if the average improves. |

[Try the six-test puzzle](math.md#which-machine-finishes-last) and [measure how much time the change saved](math.md#did-the-team-really-save-time). For a larger question, [give `factory-goal` or `factory-research` a budget and a stopping rule](portable.md#plan-an-experiment). Keep the best qualifying option from any round. Only distinct measured options count as completed trials.

To tune the research process itself, set a savings target and a minimum acceptable quality level. Compare different budgets and waits on the same development cases. Freeze one choice before trying it on fresh cases. [See the Factory’s 40-setting experiment](../benchmarks/recall/README.md#how-we-tuned-the-rule).

## Give the finalist a fresh test

Write one line per measured idea. Include its cost, score and worst case. Keep a simple alternative in the comparison. If different ideas succeed on different cases, try borrowing one detail within the remaining budget. Count the new proposal only after measuring it. Keep the checks fixed.

In the [public CI replay](../benchmarks/evolution/README.md), the selected idea was already available at trial six. We compared 25 more options after the first 15. The extra work sometimes improved practice scores, yet the chosen rule failed to travel well. A different project changed the answer.

For a noisy metric, fix the gain worth adopting, the largest acceptable loss and the number of fresh, independent pairs. Freeze one finalist. Test both versions on the same cases. Stop early if a required check fails or success becomes impossible. Wait for the entire batch before claiming a win. [Try the local comparison](confirmation.md). A skill request alone runs no experiments.

## Try it on a Java service

Start in the Factory project. Review the [Java example](../examples/java-sqs/RetryLab.java) and [queue setting](../examples/java-sqs/template.yaml) before sharing them with your assistant. Choose one prompt in chat.

Claude Code or Kiro

```text
/factory-research files examples/java-sqs/RetryLab.java examples/java-sqs/template.yaml -- Reduce retry work without losing or duplicating any order.
```

Codex

```text
$factory-research files examples/java-sqs/RetryLab.java examples/java-sqs/template.yaml -- Reduce retry work without losing or duplicating any order.
```

The assistant can infer that retrying only failed records might save work. What if the queue ignores the failure list? The handler can appear to finish successfully while an order disappears. Check both the response and the queue setting. Count saved orders before comparing attempts.

With JDK 17 or later, try the local simulation yourself.

```sh
java examples/java-sqs/RetryLab.java
```

Expect six attempts for a full retry and four for a partial retry. Both save all three orders. The apparent three-attempt shortcut loses one order. The simulation models both settings. Check the deployed configuration separately.

In your project, [select up to three reviewed files](day-one.md#research-a-specific-file). The skill asks about gaps that matter and leaves predictions unverified until measured. For larger searches, [set a budget](iterations.md).

## Run a separate experiment automatically

For independent build checks, try this offline replay from the Factory project.

```sh
python3 tools/research.py demo
```

The runner compares five scheduling rules on 14 simulated builds. It selects one qualifying rule, then checks it on 12 fresh builds. No AI or account is required. The runner leaves the pipeline unchanged.

With [your own build history](experiments.md), use two nonoverlapping groups of 8–40 builds each. The runner can also test up to two extra proposals total, shared between local and AI-generated rules. With approved paid generation and Docker, a second AI proposal can use the first proposal’s aggregate scores. If no idea qualifies, the runner leaves the fresh group untouched. A failed final check keeps the current approach. A successful check starts a discussion.
