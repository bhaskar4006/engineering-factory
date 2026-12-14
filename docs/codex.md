# Use Codex

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

A network retry should leave the customer with the same receipt. Give Codex that goal first and let it trace how the application handles a second request.

For the example, start `codex` in the disposable [Checkout practice folder](parallel-work.md). In [your own project](day-one.md), replace the example with your goal. Use your existing account. Normal model usage and data policies apply.

Type `$` in Codex chat, outside the terminal shell. Pick the skill name and add your goal in the same message. A plain question does not explicitly select a skill.

```text
$factory-goal Fix checkout so a retry applies a coupon only once. Keep other coupons working. Add and run local tests.
```

Select this command in the main session. Where supported, Codex dispatches two read-only subagents. The coordinator collects both answers and is the only writer for implementation requests. For another project, open [a separate session](parallel-work.md). Native tools and permissions vary. Look for actual worker results or an explicit fallback.

## Standalone research

This option uses the three [planning skills](portable.md) or the full Factory checkout.

For a larger comparison, add `Budget 10 options. Stop after 3 misses.` to `$factory-goal` or `$factory-research`. [See what counts as a miss](portable.md#plan-an-experiment).

```text
$factory-research Our order worker retries successful messages too. What test would catch a lost order?
```

Expect a comparison, a case to preserve and a stop rule. In the Factory checkout, inspect the [two example files](../examples/java-sqs/README.md) before trying

```text
$factory-research files examples/java-sqs/RetryLab.java examples/java-sqs/template.yaml -- Which retry loses B?
```

The assistant should connect the per-record response with the event mapping. Use the Java command in the exercise to check the prediction yourself. Use [selected files](portable.md) from your own stack for real work.

## Choose one task

| In any project with the three skills | What you get |
|---|---|
| `$factory-grill Should a duplicated order ever be saved twice?` | A question to resolve with the owner |
| `$factory-research How can we detect missing orders?` | A comparison with a test |
| `$factory-design Retry failed messages and preserve successful orders.` | A draft to review |

For a small change in your project's language, [add `--with-build`](project-build.md) and use `$factory-build files PATH -- GOAL`. It proposes an edit and test in chat. You apply and test the change.

For the full Factory checkout, [prepare these examples](cli-lab.md) before using them.

| In Engineering Factory | Scope |
|---|---|
| `$factory-map reports/ticket` | One approved package summary |
| `$factory-build demo hello-01` | One new file at `runs/hello-01/candidate/examples/greeter/src/greeter.py` in a reserved folder |
| `$factory-review runs/hello-01/evidence` | Optional independent critique in a fresh session |
| `$factory-monitor reports/tour` | Explain the saved delivery snapshot once |
| `$factory-monitor reports/tour/health.json` | Read the [service receipt](canary.md#let-factory-monitor-explain-the-window) for one interval in a separate request |

No skill approves a change. Keep periodic [retrospectives](retrospective.md) manual. For an approved private Python pilot see the [operator instructions](cli-lab.md#private-python-pilot).

## Verify discovery and limits

Use `/skills` or type `$`. Check the exact path, including the hidden `.agents/skills` folder. Reopen Codex after installation. Each `agents/openai.yaml` disables implicit invocation. The [root instructions](../AGENTS.md) apply in the Factory checkout. Your application keeps its own instructions.

Run `python3 -m unittest -v tests.test_codex_skills tests.test_portable` in Engineering Factory for offline checks. [Validation details](validation.md#portable-skills) explain the native CLI exercise. File rules guide the model. They cannot isolate its filesystem or erase previous context. Use a clean, approved session.

[Official skills guide](https://learn.chatgpt.com/docs/build-skills) · [Project instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
