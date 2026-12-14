# Use Claude Code for headless build and review

A team can try its first design in a [Claude Code conversation](claude-code.md). When the same bounded task needs to run through the supervised builder, this separate, optional API route keeps generation and review distinct.

Use a trusted operator terminal outside an interactive agent session. Never pass a subscription login or an OAuth token to this adapter.

## 1. Prepare an approved environment

- Use the [private pilot runbook](runbook.md) for source scope, human approvals, GitHub read access, the pinned Linux test image, and a separate release decision.
- Install the [official Claude Code CLI](https://code.claude.com/docs/en/setup). Choose a trusted native executable on an absolute `PATH` entry and verify its location and version. Use a current release supporting all the flags below. Unsupported flags stop the build. The offline tests install nothing and call only a temporary fake executable.
- Obtain permission to send the selected issue, source files, and proposed diff to Anthropic. Review the design and any additional context used by the chosen workflow. Confirm provider data handling, retention, budget and model access. Supply `ANTHROPIC_API_KEY` from an approved secret manager only when building. Use a dedicated API key and a provider-side spend limit. Keep credentials out of the policy, issue, command arguments, logs and chat.

```sh
command -v claude
claude --version
python3 -m unittest -v tests.test_claude_cli
```

## 2. Select the provider per role

In your existing private `pilot.local.json`, set these two fields and keep the rest of your policy. For example, after checking model availability and pricing, you can choose separate model families for generation and review.

```json
{
  "builder": "claude-code:sonnet",
  "reviewer": "claude-code:opus"
}
```

Model aliases can change. Prefer a supported full `claude-code:claude-…` model ID when you need repeatability. Claude IDs require the prefix. Keep the original OpenAI ID on either role to use OpenAI for that role. Mixed-provider work needs explicit approval for both destinations and the corresponding API keys. A second reviewer context can still share the first model's blind spots.

Re-run the plan after every policy change. Replace the sample issue number and use a fresh output directory. Inspect the complete plan and each provider destination before using its SHA-256.

```sh
python3 factory.py --policy pilot.local.json plan 17
```

The following live build can incur API charges. Replace the placeholder with the approved digest only after reviewing the plan.

```sh
python3 factory.py --policy pilot.local.json build 17 --approve 'PLAN_SHA256' --out runs/issue-17-claude-01
python3 tools/cost.py runs/issue-17-claude-01
```

Review `change.diff`, `evidence.json` and independent CI. A live build produces local evidence. Drafting a PR is a separate operation.

## 3. Understand what is isolated

Every invocation starts a fresh `claude --bare --restricted -p` process with an empty working directory, a temporary home and config, and a minimal environment. The adapter inherits the explicit Anthropic key. It does not forward GitHub credentials, other model credentials, custom API hosts, proxy variables, or your normal CLI session. If organization policy requires an enterprise gateway, pause and have the integration reviewed for that environment.

- Built-in tools are disabled with `--tools ""`. The invocation blocks MCP tools, omits external MCP servers, disables slash commands, browser integration and session persistence, and denies permission prompts. Bare mode skips hooks and project discovery. Managed organization settings can still apply. These CLI restrictions rely on a trusted executable and host.
- Approved data and the task instructions go to standard input as JSON. A fixed system prompt and a schema travel in the argument list. The adapter removes path enum values from that schema, then enforces exact path membership and the response structure locally. Only successful `structured_output` results are accepted. Free text, duplicate keys, malformed values, denied tool calls and incomplete results stop the run.
- The child receives no GitHub write authority. The trusted parent runs the Docker checks. Printed CLI errors and raw provider diagnostics are excluded from usage records. Local diffs, evidence, and a model's review text can still contain private source.

## 4. Budget and recover

One successful standard build uses one builder invocation and two independent review invocations. A CLI invocation can make multiple provider requests. Each has a 180-second process timeout, a three-turn limit and a $2 estimated stop threshold. A two-issue batch therefore reserves six logical invocations, with six separate thresholds. Claude Code checks a client-side estimate, so costs can pass the threshold. The factory's invocation count and token reports cannot enforce a dollar budget.

`usage.jsonl` records requested and, when unambiguous, resolved model IDs, status and token counts. Input totals include uncached input, cache reads and cache writes when all are reported. The local three-rate cost sheet cannot price cache writes or multiple model IDs in one invocation. Such rows deliberately show incomplete coverage and stay out of the subtotal. A timeout can still incur cost. Check the provider's usage ledger before retrying. Start a fresh attempt after correcting the cause.

See Anthropic's [headless mode and structured outputs](https://code.claude.com/docs/en/headless), [CLI flags](https://code.claude.com/docs/en/cli-reference) and [cost tracking](https://code.claude.com/docs/en/agent-sdk/cost-tracking) for implementation details.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
