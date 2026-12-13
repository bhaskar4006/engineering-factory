# Give AI a goal to investigate

Describe the outcome and what must keep working. The research skill develops its own idea from the evidence you share, looks for a case that would break it and revises it once if needed. It proposes a test for your codebase. A developer runs the test.

For any stack, start with a question in `/factory-research` (Claude Code or Kiro) or `$factory-research` (Codex). For example, “Six independent checks run in order. How could we finish sooner with two workers and keep all six checks?” With a question alone, the assistant uses only your words.

## Try it on a Java service

Start in the Factory project. Review the [Java example](../examples/java-sqs/RetryLab.java) and [queue setting](../examples/java-sqs/template.yaml) before sharing them with your assistant. Choose one prompt in chat.

**Claude Code or Kiro**

```text
/factory-research files examples/java-sqs/RetryLab.java examples/java-sqs/template.yaml -- Reduce retry work without losing or duplicating any order.
```

**Codex**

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
python3 research.py demo
```

The runner compares five scheduling rules on 14 simulated builds. It selects one qualifying rule, then checks it on 12 fresh builds. No AI or account is required. The runner leaves the pipeline unchanged.

With [your own build history](experiments.md), use two nonoverlapping groups of 8–40 builds each. The runner can also test **up to two extra proposals total**, shared between local and AI-generated rules. With approved paid generation and Docker, a second AI proposal can use the first proposal’s aggregate scores. If no idea qualifies, the runner leaves the fresh group untouched. A failed final check keeps the current approach. A successful check starts a discussion.
