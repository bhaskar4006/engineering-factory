# Start here

Start with `factory-goal`. Describe the outcome you want and what must keep
working. Leave the solution open. Ten guides cover normal use; everything
else is [Research](#research), kept for when you want the evidence.

## The ten user guides

1. [Start: your first change](tutorial.md) — practice in a temporary folder, then check a simulated release. Includes [what each of the eight skills does](tutorial.md#open-the-instructions).
2. [Install the coordinator](../INSTALL.md) — begin with a read-only question in your own project. Client notes: [Claude Code](claude-code.md) · [Codex](codex.md) · [Kiro](kiro.md).
3. [Review: who should check this change?](review.md) — choose the reviewer and the evidence they need.
4. [When to stop exploring](iterations.md) — budget distinct options, stop on a rule, keep the baseline if nothing qualifies.
5. [Confirm a result](confirmation.md) — judge one finalist against the current version on fresh paired cases.
6. [Parallel work](parallel-work.md) — one goal per project session; researchers and counterexample hunters work read-only.
7. [Why this workflow](why.md) — what the factory adds, and the 2027 vision.
8. [Try the demo without installing](../examples/welcome/README.md) — find the missing test in two minutes.
9. [Find a command](../tools/README.md) — CLI reference for the tools behind the skills.
10. [Run the tests](../tests/README.md) — verify a change the way CI does.

<a name="follow-one-change"></a>
<a name="adaptive-stopping"></a>
<a name="what-the-experiment-found"></a>
<a name="find-a-skill-or-agent"></a>
<a name="explore-by-topic"></a>

## Questions

**Which skill do I start with?** `factory-goal`, always. The other seven are
separate choices for when the coordinator's loop is more than you need.

**Will it edit my code?** Only on request. A first run can be entirely
read-only, and the coordinator shows evidence before proposing a change.

**Plugin or per-project install?** The Claude plugin is two commands and
namespaced. The installer copies the coordinator into one project and also
serves Codex and Kiro. See [INSTALL.md](../INSTALL.md).

**What does exploration cost?** You set the budget: "Budget 10 options. Stop
after 3 misses." Skip the search entirely for a routine fix; start with a
failing test. See [when to stop](iterations.md).

**What if the work takes more than one session?** State lives in files:
a feature list with pass/fail and a progress file naming the next step,
one feature at a time, commit after each. See
[work that outlasts one session](long-running.md).

**What data leaves my machine?** The skills are Markdown instructions, and
the optional checkpoint hooks run locally, only in projects that opt in with
a `.factory/` folder. There is no server, account, or telemetry; nothing is
sent beyond your own assistant session. See [SECURITY.md](../SECURITY.md).

**Where is the evidence for the stopping rule?** Behind [Research](#research):
the math, the simulations, and the replay that rejected its own rule.

## Research

Studies, design background, and operating notes. Nothing here is required
for normal use, and no page has been deleted — old links keep working.

### Studies and experiments

- [The math behind the workflow](math.md) · [Automatic research for a CI bottleneck](experiments.md) · [Find failures earlier in serial CI](lab.md)
- [Give AI a goal to investigate](ai-research.md) · [An implementation agent with a fixed evaluator](agent.md) · [Four optional CLI exercises](cli-lab.md)
- [Did the fix break a passing test?](junit.md) · [Verify your installation](validation.md) · [Appendix: comparisons and acknowledgments](appendix.md)
- [Benchmarks](../benchmarks/README.md) — recall simulations and the CI-history replay.

### Design and background

- [Choosing a software factory](research.md) · [Offline comparison with AI Software Factory](comparison.md) · [Choosing a requirements workflow](spec-research.md)
- [Choosing how agents build a change](agent-references.md) · [Trace a change across repositories](architecture.md) · [Find the owner and consumers of a change](catalog.md)
- [Draft a catalog from local Git commits](discovery.md) · [Give an agent a map of several repositories](meta-repo.md) · [When a change crosses a package boundary](spec.md)
- [Get a proposal for your codebase](project-build.md) · [Use the pattern with your own tools](pattern.md) · [Prepare a peer review from two commits](change.md)
- [Check a rule that must never break](contracts.md) · [Choose a workflow](tools.md)

### Operating the factory

- [Give your project one goal](day-one.md) · [A first lab for two engineers](onboarding.md) · [Project setup and privacy](portable.md)
- [Set up Herdr](herdr.md) · [One worktree, one project, one conversation](sessions.md) · [One local Git worktree per task](worktrees.md)
- [Run independent builds side by side](parallel.md) · [Working in parallel](10x.md) · [Trace a push through deployment](pipeline.md)
- [Check a deployed service once](canary.md) · [Read a health receipt](canary.md#let-factory-monitor-explain-the-window) · [Run the review handoff](dashboard.md)
- [Reconcile model usage after a run](cost.md) · [Measure progress toward autonomy](readiness.md) · [A manual retrospective for recurring friction](retrospective.md)
- [Operate a private pilot](runbook.md) · [What to run on a timer](schedules.md) · [Plan a release and open issues](release.md)
- [Use Claude Code for headless build and review](claude-transport.md)

