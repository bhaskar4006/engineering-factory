# Four optional exercises in the Factory checkout

For [work on an existing application](day-one.md) use its own tests. The exercises below use synthetic data in a separate, trusted Engineering Factory checkout. Run terminal commands yourself. Use new output names for each rehearsal. Review each file and check the whole path for links before giving it to a model.

In chat use `/` for Claude Code or Kiro, and `$` for Codex. Use Kiro's regular agent for these four exercises. A model request can cost money. Choose only the exercise you need.

## Map a shared change

```sh
python3 tools/spec.py demo --out reports/ticket
```

Review `reports/ticket/context.json`. Ask `/factory-map reports/ticket` or `$factory-map reports/ticket`. Identify the package, what it needs and who depends on it. Any missing caller or conflicting revision needs an owner to check. The skill reads one file and cannot verify source behavior. For a real contract, prepare a [reviewed packet](spec.md).

## Follow a revision

```sh
python3 tools/pipeline.py --demo --out reports/tour
```

Review `reports/tour/state.json`. Ask `/factory-monitor reports/tour` or `$factory-monitor reports/tour`. Compare the result with `reports/tour/index.html`. Find the revision that reached production for PR 218. Its merge commit differs from the original push.

Continue with [the service receipt](canary.md#let-factory-monitor-explain-the-window). The same release can pass delivery checks and still leave a customer waiting. A [live watch](pipeline.md) needs a separate terminal command and approved read access.

## Propose one small change

Use a dedicated checkout, one writer and a fresh session. Check the [demo policy](../pilot.json), [design](../examples/design.json), source and output paths for links and sensitive data. Keep withheld tests separate. In your terminal reserve a fresh run. If the second command fails, stop and use a new ID.

```sh
mkdir -p runs
mkdir -m 700 runs/hello-01
```

Confirm no `candidate/` or `evidence/` exists there. Entering `/factory-build demo hello-01` or `$factory-build demo hello-01` confirms these operator checks. Inspect the proposed path and content. The only candidate allowed here is `runs/hello-01/candidate/examples/greeter/src/greeter.py`. Kiro gives you text to inspect and save as a new file yourself. Reject edits elsewhere. Never execute a generated proposal directly on the host.

After the [Docker setup](onboarding.md#3-bring-your-own-patch), use the trusted checks with the pinned image.

```sh
python3 factory.py check . runs/hello-01/candidate --design examples/design.json --out runs/hello-01/evidence
```

Expect the original code to pass existing tests and fail the new case for the right reason. The candidate must pass both. Review the complete diff and the consuming application independently. Local evidence cannot authorize a draft.

## Request an independent critique

Only if helpful, start a separate fresh session independent of the author. Inspect the evidence first. Ask `/factory-review runs/hello-01/evidence` or `$factory-review runs/hello-01/evidence`. Expect a critique of `evidence.json` and `change.diff`, including a counterexample and missing evidence. Resolve design, complexity, latency, concurrency, recovery and integration concerns under [project review rules](review.md). A pass cannot establish service health.

For a stand-alone rehearsal without Docker, run `python3 factory.py demo --out runs/hello-demo` in a trusted Factory checkout. Use `runs/hello-demo` as the review argument. These reviews are simulated.

## Private Python pilot

1. Follow the [runbook](runbook.md). Use only an approved private workspace, one existing Python module under `src`, a deterministic function and a fresh run ID. Keep withheld checks in a separate verification environment.
2. Reserve `runs/task-01/` and preserve relative paths under `runs/task-01/baseline/`. Prepare `pilot.local.json` and a separately reviewed `design.local.json` in the root. Ask for a Factory Python pilot when requesting a draft with the design skill. A general human handoff cannot be passed to the writer.
3. Confirm a distinct owner and reviewer, compatibility, rollback, model permissions, link-free reviewed inputs, one writer and absent output paths. Only then enter `/factory-build private task-01 reviewed` or `$factory-build private task-01 reviewed`. The last word is a declaration. It cannot authenticate a reviewer.
4. Inspect the proposal. In Kiro, manually save the approved text as a new file under `runs/task-01/candidate/` at the exact editable path from the policy. For example, with working directory `service` and entrypoint `src.orders.submit`, the editable file `service/src/orders.py` goes in `runs/task-01/candidate/service/src/orders.py`. Stop if the destination exists. In all clients verify separately in the trusted environment.

```sh
python3 factory.py --policy pilot.local.json check runs/task-01/baseline runs/task-01/candidate --design design.local.json --out runs/task-01/evidence
```

Keep the full evidence private. A human owns publication and release decisions.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
