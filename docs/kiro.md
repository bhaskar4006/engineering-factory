# Use Kiro

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

A network retry should leave the customer with the same receipt. Give Kiro that goal first and let it trace how the application handles a second request.

For the example, open the disposable [Checkout practice folder](parallel-work.md) in Kiro IDE or Kiro CLI V3. In [your own project](day-one.md), replace the example with your goal. Start a fresh chat with the regular agent. Select the command and add the goal in the same message.

```text
/factory-goal Fix checkout so a retry applies a coupon only once. Keep other coupons working. Add and run local tests.
```

If the client exposes approved read-only subagents, the coordinator can delegate two assignments. Otherwise look for a stated fallback. Only implementation goals permit edits and checks. [Use a separate session for another project](parallel-work.md). Signed-in Kiro delegation has not been verified here.

## Standalone planning

For a larger comparison, add `Budget 10 options. Stop after 3 misses.` to `/factory-goal` in the regular agent or to `/factory-research` with the planning skills. [See what counts as a miss](portable.md#plan-an-experiment).

If you installed the three planning commands, choose the optional factory-guide agent. From a terminal you can select it directly.

```sh
kiro-cli --v3 --agent factory-guide
```

Before using private files, check [the guide's permissions](../.kiro/agents/factory-guide.json) and [confirm the skills appear](#check-discovery). Sign in using your approved account. Model usage can cost money. In chat, select the slash command and add your question.

```text
/factory-research Can we retry a failed order without repeating successful writes?
```

The answer should suggest a duplicate-delivery test. In the [Java example](../examples/java-sqs/README.md), review both files and try a question with evidence.

```text
/factory-research files examples/java-sqs/RetryLab.java examples/java-sqs/template.yaml -- Which retry loses B?
```

Allow only those two reads. Look for the handler's retry decision, the `ReportBatchItemFailures` setting and the missing-configuration case. Run `java examples/java-sqs/RetryLab.java` yourself to test the prediction.

## Add the three planning skills to an application

For the coordinator alone, use [the goal installation](day-one.md). For the planning set, start in the Factory directory and replace `../orders` with an existing application folder. Preview first.

```sh
python3 -IB skills.py ../orders --client kiro
```

If all [four paths](portable.md) look right, install them.

```sh
python3 -IB skills.py ../orders --client kiro --install
```

Reopen the orders project. Replace the example paths with its own files. Use `/factory-grill` for one missing requirement, `/factory-research` to compare options or `/factory-design` to draft the change. The guide requests `disclose_context` to load a selected skill and `read_file` for approved files. Its rules ask before access. Confirm the skill name and decline any extra context. It excludes MCP configuration and Powers. It sets no default agent or global permissions.

Want a patch suggestion? Add `--with-build` to preview and install. This adds a fifth file. Use the regular Kiro agent for [`/factory-build files … -- GOAL`](project-build.md). The assistant proposes an edit and test in your project's language, in chat only.

Already using Kiro Specs? Keep the existing Spec as the source of truth. A person can take the output into three places.

| Spec | Example to keep |
|---|---|
| Requirement | When B fails, A and C retain one saved order each. |
| Design | Return B's message ID and enable partial batch failures together. |
| Task | Test a duplicate, a repeated failure and a missing mapping. Assign rollback. |

## In the full Factory checkout

The regular Kiro agent can also use `/factory-map`, `/factory-monitor`, `/factory-review` and `/factory-build` with the [prepared inputs](tools.md). Use a fresh, independent chat for a human-requested critique. The separate `demo` and `private` exercises return a Python proposal in chat only. Inspect and save it separately before using the [local check](onboarding.md#3-bring-your-own-patch). Keep the planning guide for the three planning skills.

In the full checkout, [follow a simulated rollout](tutorial.md#monitor). Select `/factory-monitor reports/tour` for the delivery report. Separately select `/factory-monitor reports/tour/health.json` for a saved service receipt. Each reads one local file.

## Check discovery

Type `/` and find the command in chat. In the IDE check Agent Steering & Skills. In CLI V3 try `/config skills`. Kiro CLI 3.7.1+ can also discover `.agents/skills`. The workspace's `.kiro/skills` copy takes precedence over a same-named workspace Codex copy. Choose the Kiro definition.

Kiro can load skills automatically. These instructions require an explicit human selection and tell the model to do nothing on an automatic match. This is a prompt instruction. It cannot guarantee which context Kiro loads. Review active tools and any inherited project instructions. No Factory hooks are installed.

The offline checks covered skill structure and CLI V3 recognition. Full agent validation and chat require sign-in. [Run the acceptance check](validation.md#portable-skills) before use with your team.

[Kiro skills](https://kiro.dev/docs/skills/) · [Agent configuration](https://kiro.dev/docs/custom-agents/configuration-reference/) · [Kiro Specs](https://kiro.dev/docs/specs/feature-specs/)
