# What this factory adds

**Two patches both pass three of four examples. Only one should survive.** A change that fixes whitespace-only inputs by stripping every name breaks an existing caller. Keeping the passing examples as a set catches a regression that a count hides. Run `python3 start.py` and compare the first two attempts.

The useful design choices below combine existing techniques. They make no claim of novelty across the industry or a guaranteed productivity improvement.

| Engineering decision | Established approach | What this implementation does | Where to verify it |
|---|---|---|---|
| How much design is enough? | [Spec Kit, OpenSpec and requirements interviews](spec-research.md) organize questions and decisions. | A simple fix can skip the extra paperwork. A shared change binds two concrete examples, direct consumer checks and the relevant part of the pinned graph. Adding a caller changes the plan. Renaming an unrelated team can leave it intact. | [Worked spec](spec.md) · [tests](../test_spec.py) |
| Which candidate should survive? | [Karpathy's autoresearch, AutoRA and Helmick's design process](agent-references.md) inform planning and evaluation. | Product changes have to keep **every** passing example and improve at least one. Numerical experiments use a separate fixed evaluator, untouched comparisons and a stop budget. The product builder cannot retry against the withheld test. | [Implementation loop](agent.md) · [40 decisions](iterations.md) |
| Can two people work at once? | [Archon and Symphony](research.md) coordinate tasks and workspaces. | The planner detects declared file and dependency conflicts. A person can reserve worktrees, preview a terminal layout and bound concurrent builds. Research gets its own lane. No worker starts at checkout. | [Worktrees](worktrees.md) · [Parallel safety](parallel.md) |
| Who needs to review? | People, project rules and independent checks protect production. | An optional offline screen inspects verified evidence, type stability and risk. Tiny eligible changes still require a person to decide under the actual policy. Complex changes get targeted peer questions. A local check can skip models entirely. | [Three contrasting examples](review.md) |
| What should a peer check first? | A Git diff shows changed paths. Dependency catalogs list possible consumers. | The optional local comparison connects two commits to direct and indirect callers and a prior decision. It asks at most three questions. Stale pins suppress mapping. | [Use any language](change.md) |
| Has this change shipped? | GitHub provides checks, pull requests and deployment records. | Each observed push gets a stable workstream. The tracker separates PR head from merge commit, retry from failure and staging from production. An absent or conflicting record stays visible. | [Try the six-revision tracker](pipeline.md) |
| Did the deployed service meet its limits? | [Canarying](https://sre.google/workbook/canarying-releases/) compares a subset of requests with a control. | An optional offline check binds service evidence to a specific push, deployment, policy and window. In the example a working journey and green deployment hide a p99 regression. | [Investigate a slow release](canary.md) |
| Is the factory itself improving? | Retrospectives, paired trials and independent evaluation are established practices. | One manually selected recurring problem can earn a small experiment on new cases. Improvement, other regressions and cost in minutes matter together. No hook, self-edit or permission change follows. | [Manual monthly review](retrospective.md) |

## What the tests changed

- **Stronger tests beat a bigger claim.** The [controlled Archon comparison](comparison.md) initially missed a nonbreaking space. A later critique caught two more omissions involving real names that looked like placeholders. With the same improved test, both runners rejected all eight faulty implementations. A managed agent platform may suit you better if queue orchestration is the bottleneck.
- **The fastest candidate can be wrong for tomorrow.** In the [40-trial experiment](iterations.md), a correction helped when estimates excluded startup cost. The median got 5.08% worse when estimates became accurate. The baseline remains the default.
- **Ask who will act on the output.** A [70-context challenge](../benchmarks/routing.md) showed that a pure function can affect money, permissions or customer decisions. Only a person can check actual use. Uncertain cases go to a peer.
- **Parallelism has a cost.** The [local Docker trial](../benchmarks/README.md) showed median reductions of 25.5% and 23.9% across two runs of 40 matched pairs. Eighteen pairs slowed down. Opt into two workers where capacity allows.
- **A passing pilot still has limits.** The automated code-writing path is for constrained Python changes. Live model behavior, communication overhead, production reliability and financial return require a trial with your own services. Fresh model contexts can share blind spots. Keep mandatory project review, ownership and release procedures.

## What to try with your team

Pick one familiar, reversible task. Have a teammate define a convincing wrong answer first. Measure total active minutes including review and correction, elapsed time to a verified release and escaped defects. Compare similar work using your current method. Include failed attempts and task takeovers. Remove any extra step that repeatedly changes no decision unless your policy requires it. See [how to plan a comparison](readiness.md).
