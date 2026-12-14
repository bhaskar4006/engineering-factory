# An implementation agent with a fixed evaluator

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

An implementation can look convincing right up to the moment it meets an example the author never saw. In this optional Python exercise the builder can change its proposal, while a separate evaluator owns the test. For project setup, [install the coordinator](../INSTALL.md).

Use this agent on a small, deterministic Python function where several concrete inputs and outputs describe the change. It combines an approved design, a bounded implementation loop, a fixed test the builder never sees, and two fresh reviews. Run the simpler [single attempt](runbook.md) when the change cannot be expressed as function examples. Use the [research runner](experiments.md) to optimize timing after correctness is established.

## Rehearse the loop

One attempt means no retry. Two attempts allow one retry. Three allow two. Give a new attempt feedback on the visible examples and keep the last improvement. Stop on repeated code, an exhausted budget or a failed final check. The [40-schedule experiment](iterations.md) is a separate research tool.

```sh
python3 tools/agent.py demo
# With the pinned image already pulled
python3 tools/agent.py demo --docker
```

Three fixed proposals exercise the selection algorithm without making a model request. The first fixes an empty name. The second also fixes whitespace but breaks a padded name. It loses a required case, so it is discarded even though its total score ties the first. The final proposal preserves all four cases. Only then is the stronger independent test run on the proposed revision. Inspect the three diffs, `trials.jsonl`, the approved design, `change.diff` and `evidence.json` under the printed folder. Demo reviews are simulated.

## Approve one design

Start with the private sandbox setup and reviewed issue from the [live runbook](runbook.md). Keep the harness in a trusted checkout. Put designs and plans in the team's private version control. Do not copy a ready-made approval into a real issue.

1. Copy [the design](../examples/design.json) to `design.local.json`. Immediately mark its status `draft`. Set the correct issue number, accountable owner and a distinct reviewer.
2. State the smallest goal, non-goals, a chosen approach, rollback, staging example and unanswered decisions. Discuss expensive-to-reverse changes with the owner. This lane rejects any unresolved question, one-way change or larger design. Use the release planner to split larger work after a person settles the architecture.
3. Set `entrypoint` to a public function such as `src.greeter.greet` inside the one editable module under the policy's working directory. Supply 2–30 distinct JSON positional argument arrays and expected JSON results. Include a currently passing invariant and a failing behavior. Use deterministic, side-effect-free code. The runner compares canonical JSON including numeric representation. It expects no other output on stdout or stderr.
4. Set one to three attempts. The maximum factory invocations are attempts plus two reviews. Keep at least one reviewer-owned counterexample outside the design and issue. Have the reviewer approve the design through the team's normal process before setting `approved`. The status field documents that decision. The CLI cannot check who authored it.
5. Inspect the issue, scoped source, model choices and all data in the plan. The same provider terms and Docker constraints as the normal build apply. All examples and the goal, choice, non-goals and entrypoint can be sent to the provider. Owners, rollback and staging fields stay in local design evidence unless also in the issue.

```sh
python3 tools/agent.py plan design.local.json --policy pilot.local.json
# Only after review, using the displayed fingerprint
python3 tools/agent.py run design.local.json --policy pilot.local.json \
  --approve 'DESIGN_PLAN_SHA256' --out runs/candidate-1
python3 tools/cost.py runs/candidate-1
# Inspect all diffs, trial decisions, test and review evidence first
python3 factory.py --policy pilot.local.json draft runs/candidate-1 \
  --design design.local.json --approve 'EVIDENCE_SHA256'
```

For a change to a shared contract, the [optional specification](spec.md) binds the reviewed callers and the two example indices to this plan, run and draft. Omit those flags for a contained change. Both the standard and iterative supervised builds request two model critiques. Local checks run without them. The cost command counts recorded usage. [Supply approved rates](cost.md) to estimate spend. If you want to run tests without a provider, follow [the local lab](onboarding.md).

## What the loop can decide

- Confirm the baseline regression passes and the holdout fails as expected before paying for generation. Establish the passing set on the visible examples.
- Each proposal gets the current best implementation, the approved examples and a short account of which cases passed or regressed. Each attempt is a fresh factory invocation with file and shell tools unavailable. The optional [Claude Code transport](claude-transport.md) can use several provider requests per invocation. Models cannot push, change policies or choose tests. The runner materializes changes in disposable environments.
- Keep a candidate only when it passes a strict superset of the existing examples. Preserve the incumbent after a regression, tie or import failure. Terminate on a repeat, invalid mapping, runner failure, out-of-scope edit or exhausted budget. Do not use this rule for tasks requiring an intentional intermediate regression.
- When all visible examples pass, perform the complete acceptance and regression checks and both reviews. A rejection stops the attempt. No holdout responses are supplied for adaptive tuning. The candidate runs beside the checker, so use external black-box testing for stronger assurance.
- The agent stores its approved design and trial fingerprint with the result. Revalidate the original design and ledger when drafting. A human checks all changes and the complete user journey in staging. The CLI never grants merge permission.

Use [tools/parallel.py](parallel.md) for batches of independent one-attempt builds. The iterative agent runs separately. Budget and coordinate its task, shared files and reviewer explicitly. Do not start both on the same issue.

## Why this shape

Size the task before building, keep an independent check and record discarded attempts. A [separate experiment](iterations.md) scores a numerical objective. A feature still has to preserve existing behavior. See the [design comparisons and acknowledgments](appendix.md).

## Further evidence

- [Anthropic on effective agents](https://www.anthropic.com/research/building-effective-agents) discusses the trade-off between fixed workflows and an agent choosing its next step. Here the agent chooses source text. Code controls the budget, file set and transitions.
- [Evaluation guidance](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) distinguishes observed outcomes from grader opinions. Preserve failed attempts, compare deterministic outputs, and calibrate review judgments with people. A single successful attempt says little about consistency.
- [Long-running agent harnesses](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) and [OpenAI's harness case study](https://openai.com/index/harness-engineering/) motivated durable state and explicit examples. Only send the context needed for a slice. A [study of repository context files](https://arxiv.org/abs/2602.11988) found additional context could raise cost without consistent accuracy gains in its settings.
- [SWE-bench](https://www.swebench.com/SWE-bench/) emphasizes reproducible containerized evaluation. No SWE-bench score is claimed. [Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) motivates fast mainline feedback. [Google SRE's canary guidance](https://sre.google/workbook/canarying-releases/) informs a later, separately authorized release design with control comparisons, stop thresholds and rollback.
