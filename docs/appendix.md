# Appendix · comparisons and acknowledgments

Give AI room to explore and give someone else a trustworthy way to challenge the result. This appendix separates what we measured from the ideas that informed the design.

Two local verification paths ran the same ten implementations. The remaining research included source reviews, selected component tests and public documentation. These results cannot rank coding models, vendor products or complete delivery systems.

## What we ran

| Investigation | Evidence | Limit |
|---|---|---|
| [Cole Medin's AI Software Factory CI helper][ci] and our verifier | The original unit test caught 1 of 8 planted defects. With matching acceptance tests both caught 5, then 6, then 8. Both accepted two good changes. [Replay 90 decisions](comparison.md). | Local fixtures. No live Archon orchestration, agent contest, hosted CI or automated merge. |
| [Mike Helmick's design-process][design] | A [startup smoke test][smoke] passed with a plugin path containing a space. We also inspected its design and review instructions. | No installed hook, plugin adoption or paid evaluation. |
| [AutoRA and Archon manifests](../benchmarks/package-maps.md) | Independent checks of eight Python repositories and 19 JavaScript manifests found 64 direct relationships and 12 additional matches for review. | Package declarations cannot establish every runtime dependency. |
| [Scheduling research](iterations.md) | We compared 40 policies on a simulated workload. The apparent winner regressed under better estimates, so the default stayed. [Actual verification timings](../benchmarks/verification/README.md) tested a separate recommendation. | One test suite cannot predict a team's productivity. |
| [Java and AWS](../examples/java-sqs/README.md) | A local Java model exposed a lost order. We also installed the three planning skills alongside selected [Java handler][handler], [SAM][sam] and [Maven][maven] files from AWS Powertools and checked the paths. | The project files were inspected without building or deploying the AWS sample. |

## What informed the design

Thank you to [Ebrahim Shah](https://www.linkedin.com/in/ebrahim-s-9aaba4111/) for helping me discover [Andrej Karpathy’s autoresearch][training].

| Reference | Practice we kept | Boundary |
|---|---|---|
| [AI Software Factory policy][policy] and [runtime checks][runtime] | Exercise a user-visible action, include a plausible broken case and attach evidence to the reviewed revision. | A human checks the deployed service and owns the release. |
| [Ether's product description][ether] | Identify the owner, approved inputs, spending limit and stop rule. [Example](portable.md#one-light-check-before-a-shared-pilot). | Vendor documentation. Account permissions, hard limits and audit controls depend on the host. No live Ether trial. |
| [AutoRA][autora] and [Andrej Karpathy's autoresearch][training] | Separate proposal, measurement and judgment. Freeze the test and budget before starting. | These are separate projects. We inspected the training loop without running GPU training. |
| [Design-process, Superpowers, Aider and OpenHands](agent-references.md) | Choose a reversible slice. Give a reviewer the evidence needed to challenge it. | Fresh model sessions can share errors. |
| [Symphony][symphony] and [GitHub Copilot](research.md) | Isolate concurrent work and keep the issue and pull request visible to the owner. | Evaluate managed orchestration separately if it would remove a real bottleneck. |
| [Spec Kit, OpenSpec, Backstage and Pact](spec-research.md) | Resolve the important ambiguity, find consumers and check compatibility before a shared change. | A short example is often enough for one local fix. |
| [AWS Powertools Java][batch] and [AWS CDK][cdk] | Check both the per-record response and the setting on the event source. | Configuration in source cannot establish what is running. |

## Search and confirmation

Research notes from December 15, 2026. The [Factory study](../benchmarks/evolution/README.md) compares mechanisms with local code and public histories. It makes no claim about which model or external framework is fastest. The two AlphaEvolve sources describe the same project.

| Sources | Idea we tested or kept | What remains open |
|---|---|---|
| [AlphaEvolve article](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/), [paper](https://arxiv.org/abs/2506.13131) and [public implementation](https://github.com/google-deepmind/alphaevolve/blob/c42694909d50f92cb01c2d50916f022b1c7e74d1/src/components/evolution_database.py) | Start with a measurable objective, test cheaply, then use an independent evaluator. The public code includes greedy and island-based strategies. | A high score helps only if the evaluator captures what users need. |
| [CodeEvolve](https://arxiv.org/abs/2510.14150), [implementation](https://github.com/inter-co/science-codeevolve/blob/a43fd88270e5a38f1e0dda1e7d834f7d7b58f85b/src/codeevolve/evolution.py), [GEPA](https://arxiv.org/abs/2507.19457) and [ShinkaEvolve](https://arxiv.org/abs/2509.19349) | Keep alternatives that excel on different cases, combine ideas and check for duplicates. | Our small search found no consistent reason to maintain a large archive. |
| [Hill Sampling](https://arxiv.org/abs/2609.25510), [Fork-and-Flush](https://arxiv.org/abs/2610.07447) and [FrugalEvo](https://arxiv.org/abs/2610.03675) | Compare against one strong incumbent. Count the cost of duplicate proposals and parallel branches. | Fresh contexts can help long tasks escape local optima. Equal evaluations need not cost equal tokens. |
| [Shopify’s account](https://shopify.engineering/autoresearch), [its research tool](https://github.com/davebcn87/pi-autoresearch), [AutoResearch at Production Scale](https://arxiv.org/abs/2609.30541) and [Demystifying the Autoresearch Harness](https://arxiv.org/abs/2611.28244) | Keep a short, retrievable record of each option. Track the cost, outcome and failure case. | Changing environments, forgotten trials and an overly narrow score can all mislead a long search. |
| [AutoAssumption](https://arxiv.org/abs/2611.14844), [Continual AutoResearch](https://arxiv.org/abs/2611.05108) and [BayesianAgent](https://arxiv.org/abs/2612.12718) | Ask which assumption would reverse the result. Try reused ideas alongside a plain control. | Predicting where to spend the next trial merits a separate test on larger, costlier searches. |
| [A December study of noisy acceptance](https://arxiv.org/abs/2612.15967), [infrastructure noise](https://www.anthropic.com/research/infrastructure-noise) and [coding evaluation quality](https://openai.com/index/separating-signal-from-noise-coding-evaluations/) | Freeze the scorer, compare like with like and give one finalist a fresh test. | A repeated measurement can still share a machine incident. Sample counts and error rates are specific to the experiment. |
| [RadonBench](https://arxiv.org/abs/2610.33259) and [a December 15 geometry study](https://arxiv.org/abs/2612.20719) | Record near misses separately from verified results. A construction can establish an upper bound. | A winning example alone cannot prove optimality. |
| [HER-Bench](https://arxiv.org/abs/2612.09903), [engineering a harness](https://martinfowler.com/articles/exploring-gen-ai/harness-engineering.html) and [evaluating agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) | Give the builder feedback on development tasks and reserve different tasks for evaluation. Match each instruction with a check. | HER-Bench tested research tasks from 37 papers. Testing a planning skill in a real repository is a separate question. |

The [statistical lesson](math.md#why-wait-for-the-whole-batch) draws on [selection bias in model evaluation](https://jmlr.org/papers/v11/cawley10a.html), [adaptive holdout reuse](https://arxiv.org/abs/1506.02629), the [exact binomial test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html) and [curtailed sampling](https://arxiv.org/abs/1508.01264). Our rule counts a tie as a miss because the goal is a strict improvement. The Factory uses the Python standard library.

Keep watching for harm throughout the run. [Microsoft’s experimentation guide](https://www.microsoft.com/en-us/research/group/experimentation-platform-exp/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/) gives practical reasons to intervene early. Declaring success at an arbitrary look needs a different statistical design, such as [always-valid inference](https://arxiv.org/abs/1512.04922) or [confidence sequences](https://arxiv.org/abs/1810.08240). The [two-look comparison](../benchmarks/evolution/README.md#save-effort-on-losing-attempts) illustrates a simpler alternative with two prespecified chances to win. The local tool reserves positive decisions for the full batch.

The [input manifest](../benchmarks/evolution/sources.csv) identifies data associated with [RETECS](https://arxiv.org/abs/1811.04122), [TERMINATOR](https://arxiv.org/abs/1905.07019), [test case prioritization](https://arxiv.org/abs/2011.01834) and [its later re-evaluation](https://arxiv.org/abs/2311.13413). The Factory uses its own score and chronological split. [Read the assumptions and exclusions](../benchmarks/evolution/README.md#data-notes-and-limitations).

## What a proof can tell you

[Meta’s research page](https://ai.meta.com/research/publications/autoformbench-a-lean-formalization-benchmark-for-advanced-mathematics/) introduces the benchmark. The [AutoFormBench paper](https://github.com/facebookresearch/autoformbench/blob/main/paper.pdf) describes 341 audited Lean tasks. The [grading system](https://github.com/facebookresearch/autoformbench/blob/main/harbor/README.md) checks submissions against the original statements in a fresh workspace. A second kernel replays accepted proofs. Experts supplied the formal statements. Translating the real requirement correctly remains a separate problem.

The Factory's [contract exercise](contracts.md) borrows the distinction between the target and the proposal. A reviewer can keep an independent digest of the rules and examples. The checker explores a candidate's finite model, then replays the examples separately. A database exercise tests the crucial assumption in working code. A changed action or missing real-world case still requires review.

[Lean Kernel Verify](https://github.com/facebookresearch/lean_kernel_verify) ties its checks to specified inputs and makes uncertainty explicit. The Factory reports incomplete searches separately. The checker is original finite-state code. It neither invokes Lean nor packages Meta's benchmark data.

[Meta’s ATLAS graph rules](https://github.com/facebookresearch/atlas-lean/blob/main/docs/graph/rules.md) distinguish a stated result from its prerequisites. The [release checklist](contracts.md#carry-the-rule-through-release) applies that principle to a customer rule, a model, a tested implementation and a deployed revision. Each needs its own evidence.

## Mathematics, statistics and team design

- Optimal stopping. Thomas S. Ferguson’s 1989 paper *Who Solved the Secretary Problem?* (Statistical Science 4, pp. 282–289, DOI `10.1214/ss/1177012493`) traces its history. His [free chapter on optimal stopping, section 2.1](https://www.math.ucla.edu/~tom/Stopping/sr2.pdf) derives the 1/e limit. [Compare the exact cutoff with the software heuristic](math.md#how-many-ideas-are-enough). Random arrival, no recall and a fixed number of candidates matter.
- Statistical inference. The [worked example](math.md#what-happened-on-a-typical-build) derives the [sign-based interval](lab.md) from ordered paired gains. In [Philip B. Stark’s Berkeley notes](https://www.stat.berkeley.edu/~stark/Teach/S240/Notes/ch5.htm), find “Confidence intervals for quantiles from iid observations.” Use `q = 0.5` for the median. The [stored build measurements](../examples/iterations/ci/results.json) support the worked example. A different workload can change the conclusion.
- Team practice. [Stanford’s DreamTeam study and the field studies](research.md#why-measure-the-whole-change) suggest experiments worth trying. A result from short game rounds cannot establish a productivity gain for a permanent software team. Try one process change at a time and measure the outcome.
- Review decisions. The tutorial's 1–3 ratings illustrate an ordinal risk matrix. The [routing exercise](../benchmarks/routing.md) shows why context matters. The [implemented review screen](review.md) uses explicit rules and requires a human decision.

## Why the release revision matters

A read-only check of [AutoRA PR 702](https://github.com/AutoResearch/autora/pull/702) found head `f95499efe8` merged as `fc5cc3ea21`. The tracker found No evidence of a Pages deployment for that merge. [Deployment 3379317096](https://api.github.com/repos/AutoResearch/autora/deployments/3379317096) recorded success for `9282c97fe9` in `github-pages` on November 27, 2025. The same revision showed Awaiting target for `production`. These historical observations do not establish what the site serves today or whether that deployment included the PR. The report shows when success was recorded separately from the latest check.

[Platform and field studies](research.md) · [Agent design notes](agent-references.md) · [Specification research](spec-research.md) · [Back to the guide](../README.md)

[ci]: https://github.com/coleam00/ai-software-factory/blob/3c696c853f519da20459e91fc52c1112c5d262f8/template/harness/ci.py
[policy]: https://github.com/coleam00/ai-software-factory/blob/3c696c853f519da20459e91fc52c1112c5d262f8/template/factory/WORKFLOW_POLICY.md#L30-L44
[runtime]: https://github.com/coleam00/ai-software-factory/blob/3c696c853f519da20459e91fc52c1112c5d262f8/template/factory/RUNTIME_HOST.md#L194-L235
[ether]: https://www.ether.dev/blogs/introducing-ether/
[autora]: https://github.com/AutoResearch/autora/tree/fc5cc3ea213a5f097c72eeaf3a16016f8065acd5
[training]: https://github.com/karpathy/autoresearch/blob/228791fb499afffb54b46200aca536f79142f117/program.md
[design]: https://github.com/mikehelmick/design-process/blob/fee6100520cc448717dd8fb405404d0c8c17c25c/skills/design/SKILL.md
[smoke]: https://github.com/mikehelmick/design-process/blob/fee6100520cc448717dd8fb405404d0c8c17c25c/tests/hook_test.sh
[symphony]: https://github.com/openai/symphony/blob/be10a1b79df723d6d7612b5651c8522704dafb2e/SPEC.md
[batch]: https://github.com/aws-powertools/powertools-lambda-java/blob/85d3778ecca9e9f3d9fe0d7e1ac0126abc435053/docs/utilities/batch.md#L105-L116
[handler]: https://github.com/aws-powertools/powertools-lambda-java/blob/85d3778ecca9e9f3d9fe0d7e1ac0126abc435053/examples/powertools-examples-batch/src/main/java/org/demo/batch/sqs/SqsParallelBatchHandler.java#L43-L47
[sam]: https://github.com/aws-powertools/powertools-lambda-java/blob/85d3778ecca9e9f3d9fe0d7e1ac0126abc435053/examples/powertools-examples-batch/deploy/sqs/template.yml#L177-L183
[maven]: https://github.com/aws-powertools/powertools-lambda-java/blob/85d3778ecca9e9f3d9fe0d7e1ac0126abc435053/examples/powertools-examples-batch/pom.xml
[cdk]: https://github.com/aws/aws-cdk/blob/2b5c370074944b5f199df53ae27f5ee52dc34628/packages/aws-cdk-lib/aws-lambda-event-sources/lib/sqs.ts#L142

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
