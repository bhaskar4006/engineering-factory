# Develop with Codex

Use an installed, signed-in Codex CLI in a trusted checkout. The seven [project skills](../AGENTS.md) work with your existing Codex session. No plugin, additional model key or GitHub connection is required for this interactive exercise. Normal usage limits and charges apply. Your configured model can receive prompts, files and existing conversation context. Keep private work in an approved environment.

**Type the dollar commands inside Codex.** In a terminal shell, a dollar sign can expand a variable. Choose one skill at a time with `$` or `/skills`. Review the selected path if multiple skills have the same name. The project copy lives in `.agents/skills/factory-…/SKILL.md`.

## Try a requirements round

Start `codex` at the project root. Give the interviewer only the sanitized goal and the choices a person has already made.

```text
$factory-grill Show Guest when a visitor has no name.
```

Expect a recommendation and a counterexample. For instance, trimming every name would damage meaningful padding. Decide whether spaces count as blank, what must stay unchanged and whether formatting may mutate stored values. Use the short **Carry forward** summary and your actual answer for another round if needed. Resolve compatibility questions with the owner. Then request a draft.

```text
$factory-design Display Guest for empty or whitespace-only strings. Preserve all other names exactly. Keep storage and the API unchanged.
```

The draft is unapproved. A person resolves open decisions, confirms examples and records the owner, independent reviewer and rollback. For help selecting the right amount of specification, see [requirements research](spec-research.md).

## Inspect synthetic artifacts

Run these commands yourself in a terminal at the project root with Python 3.11+ and fresh output names. They exercise bundled fixtures. Review each artifact and its path for sensitive data and links before using it with Codex.

```sh
python3 spec.py demo --out reports/ticket
python3 pipeline.py --demo --out reports/tour
python3 factory.py demo --out runs/hello-demo
```

In Codex, select the individual task you want.

| Explicit invocation | Expected scope and result |
|---|---|
| `$factory-map reports/ticket` | One approved `context.json`. Distinguish the pinned package, upstream dependencies, downstream consumers and missing checks. |
| `$factory-monitor reports/tour` | One `state.json` snapshot. Identify the observed revisions and gaps in deployment evidence. For a batch use `$factory-monitor runs/batch-01` with a saved `summary.json`. |
| `$factory-research Would changing check order reduce the time to the first failure?` | Compare bundled references. Propose a hypothesis, evaluator, budget, stop condition and rollback. No browsing or trial execution. |
| `$factory-review runs/hello-demo` | Optional, direct human request in a fresh session independent of the builder. Critique only `evidence.json` and `change.diff`. Expect simulated reviews and the four recorded exit codes 0, 1, 0, 0. |

The [catalog](catalog.md) maps package relationships. The map skill sees only the selected packet and cannot verify source code, ownership or repository revisions. A missing consumer or any omitted relationships require a human scope check.

The critique should cite evidence or explain why each question is inapplicable. Ask for the design tradeoff, time and memory growth, latency tails, concurrency, fault handling, exceptions, security, maintainability, local tests and integration evidence. Measurements absent from the artifacts remain unknown. A person can separately run `python3 review.py demo` and consult [risk routing](review.md). Only a person determines whether the trusted policy allows a low-risk author to proceed. No skill grants approval. Never connect a review to the end of a build. Keep any periodic retrospective manual.

## Propose one separate candidate

Use a clean, dedicated checkout and a fresh session without prior review or withheld cases. Check the root, inputs and `runs/` for symlinks before use. Reserve one new directory yourself. Stop if it exists. Confirm there is no candidate or evidence folder and no other writer.

```sh
mkdir -p runs
mkdir -m 700 runs/hello-01
```

Entering this one command in Codex confirms those operator checks.

```text
$factory-build demo hello-01
```

Expect a single new file at `runs/hello-01/candidate/examples/greeter/src/greeter.py`. Inspect the proposed edit. Decline changes to existing files, settings, policy, tests or any other path. Do not execute generated code directly on the host. To check the candidate, use the trusted harness yourself after the [Docker setup](onboarding.md) with the pinned image available.

```sh
python3 factory.py check . runs/hello-01/candidate --design examples/design.json --out runs/hello-01/evidence
```

The design flag adds two Docker runs to check the visible examples on both revisions. It records which examples pass on each. Omit the flag for the four basic checks when you already know a peer will review the change.

Inspect the failure reason on the baseline, the passing candidate and preserved cases. Keep failures for investigation. If you want an independent critique, explicitly request `$factory-review runs/hello-01/evidence` in a separate fresh session. Local results cannot authorize publication.

### Private use

Reserve a fresh `runs/task-01/` in a private checkout. Put the selected trusted baseline under `runs/task-01/baseline/`. Follow the [runbook](runbook.md) for `pilot.local.json`. This route covers one deterministic function in one existing Python module under `src`. Configure a separate verification environment to keep withheld cases inaccessible to the builder. Review the input files and link-free paths, independent human design review in `design.local.json`, rollback, data permissions and destination freshness.

Only after those checks, enter `$factory-build private task-01 reviewed`. The last word records an operator declaration. It cannot authenticate the reviewer. Use a new run ID per attempt. Verify separately in the trusted environment.

```sh
python3 factory.py --policy pilot.local.json check runs/task-01/baseline runs/task-01/candidate --design design.local.json --out runs/task-01/evidence
```

## Verify discovery and limits

- Run `python3 -m unittest -v test_codex_skills` for local definition and boundary tests. If a skill is missing, check that your copy includes the hidden `.agents` directory, open the repository root, inspect `/skills` and restart Codex. Respect managed settings.
- Each `agents/openai.yaml` sets `allow_implicit_invocation` to false. [AGENTS.md](../AGENTS.md) supplies shared instructions. Skills do not install agents, hooks, tool grants, background jobs or an isolation boundary. Codex can retain previous session context. Path instructions cannot enforce exclusive creation, prevent all data disclosure or replace a filesystem sandbox.
- A separate discovery check used Codex CLI `0.172.0-alpha.2`, a temporary project and home, no account and blocked IPv4/IPv6 sockets. [App-server](https://developers.openai.com/codex/app-server/) `skills/list` reported seven enabled repository entries and zero load errors. A synthetic `codex debug prompt-input` showed the root instructions and an implicit control skill while omitting all seven factory descriptions. No model turn ran in that discovery check.
- A second test ran the same native client against a temporary, credential-free loopback provider that returned a fixed acknowledgement. In seven fresh sessions, each explicit command included its own skill instructions and none of the other six. A plain greeting question included none of those seven instruction bodies. This verifies prompt selection on that CLI build. A simulated reply cannot test live reasoning, cost, provider policies or whether the model follows the instructions.

OpenAI documents [skill discovery and explicit invocation](https://developers.openai.com/codex/skills/), [project instruction precedence](https://developers.openai.com/codex/guides/agents-md/) and [CLI options](https://developers.openai.com/codex/cli/reference/).

## Design for another language

Use `$factory-design` to draft the smallest behavior change. For a route, UI or non-Python symbol, follow the [human handoff](spec.md#a-human-handoff-in-any-language) and your normal project tests. After inspecting the synthetic exercise, you can ask `$factory-map reports/welcome` about the direct caller. The entrypoint is a description. The writer must decline a human handoff.
