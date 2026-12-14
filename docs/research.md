# Choosing a software factory

[Research appendix](appendix.md) · [Developer quickstart](../README.md)

A small, reversible change can teach a team a great deal about a workflow. Keep issue ownership, code review and the final merge in the systems engineers already use. Give an agent the goal. Give an independent reviewer the acceptance criteria, the actual diff and a way to challenge the result.

Measure the time until someone can trust the outcome, including the time spent reviewing and fixing it. That is the recommendation behind the [Factory pattern](pattern.md).

This recommendation draws on primary sources and upstream code inspection. No vendor was benchmarked head to head. The [repository README](../README.md) describes what the included software enforces.

## What the references actually do

| Option | Where it fits | Decision |
| --- | --- | --- |
| [Cole Medin's AI Software Factory][factory] with [Archon][pack] | Turns a release brief into dependent issues. It delegates work to pinned workflows, runs a black-box app check and separate review, and can merge using a scripted gate. | Borrow the user journeys and the [requirement for review evidence tied to the current revision][policy]. Consider the full stack when you have a staging environment, a calibrated test harness and capacity to maintain the runner. Start with a human merge. |
| [Ether][ether] | Governed internal apps, agents and cross-system workflows for business teams. The launch article describes inherited permissions, spend controls, audit trails and discovery of existing apps. | Reuse its governance ideas. Maintain a short catalog of approved workflows with owner, inputs, allowed systems, cost cap and retirement date. Evaluate the platform separately if non-engineers need to build tools across systems. Treat its savings as vendor case reports. |
| [AutoResearch/AutoRA][autora] | A scientific discovery framework. An experimentalist chooses conditions, a runner collects data and a theorist fits models to results. | Use this separation for engineering experiments. A full modeling framework makes sense when enough observations exist to guide a meaningful search. Small pilots can start with paired measurements and a decision log. |
| [Karpathy's autoresearch][karpathy] | Repeatedly edits a small training program with a fixed evaluation procedure and time budget. | Transfer the fixed budget and independent scoring to repeatable engineering benchmarks. Keep a separate final evaluation set to catch overfitting. |
| [GitHub Copilot cloud agent][gh] | Assign an issue in GitHub to let a managed agent open a PR. | A good alternative when the main need is issue-to-PR delivery and your organization already approves it. Compare review effort and total cost against the local path before maintaining a custom orchestrator. |
| [OpenAI Symphony][symphony] | A [specification][spec] and engineering preview for concurrent, per-issue workspaces. The reference demo uses Linear. | Borrow bounded concurrency and reconciliation of abandoned work. Consider a persistent runner when queue volume justifies ownership and monitoring. |

## Why measure the whole change

- [Three field experiments][field] pooled 4,867 developers given randomized access to a code completion tool. The researchers estimated 26.08% more completed tasks for users of the tool, with a 10.3% standard error.
- [METR's early-2025 trial][metr] randomized AI access across 246 issues for 16 experienced developers on familiar projects. Issues took 19% longer with AI. Its [February 2026 follow-up][follow] cautions that selection and parallel work made the later estimate unreliable. These studies measured different people, tools and outcomes. Neither estimates the return from this factory.
- [Stanford's DreamTeam paper][dream] tested 135 crowd workers in three-person teams over ten scored game rounds. Temporally constrained changes improved scores in that setting. Try one change per team at a time, with time to settle and a way to reverse it. The study cannot predict gains in long-lived engineering teams.
- [DORA's 2025 research][ai] describes AI amplifying existing organizational strengths and weaknesses. [SPACE][space] explains why productivity needs multiple dimensions. Track delivery, quality and developer experience together.

## Test the decision in each team

Run one experiment at a time. The offline [lab](../tools/lab.py) can replay a proposed order of serial checks. Serial replay assumes the checks are independent and retain the same costs. Confirm each promising change in a fresh trial.

For a separate trial of factory-assisted development, use this protocol. It needs ticket-level records outside the lab's aggregate input.

1. Preselect work. Choose one comparable class of low-risk tickets per team. Log every eligible ticket, including failed attempts and manual takeovers. Within each team, pair by scope and component, then randomly allocate one ticket per pair to the existing workflow and one to the factory. Keep the same acceptance standard. Count manual takeovers in their assigned group.
2. Collect evidence. Record elapsed time from ready to accepted, active engineering minutes including reviews and repairs, compute spend, reopens within seven days and a short team-level question about cognitive load. Report unfinished work and observation windows. Treat a handful of pairs as a feasibility check.
3. Count net benefit. For example, saving 40 author minutes while adding 25 review minutes and 20 repair minutes costs five extra minutes before compute. Compare the median paired difference, the range, failure counts and costly outliers. Record any changed conditions. Keep elapsed time and active time separate.
4. Set a decision rule in advance. Expand only if the improvements justify maintenance and spend, quality holds, and reviewers agree. Pause on a safety breach or serious regression. If review grows, lower concurrency. If testing dominates, invest in fixtures. Confirm promising results in another batch. After rollout, track service-level [deployment metrics][dora] separately. PR turnaround is an early signal, while DORA change lead time ends in production.

Use a private worksheet with one row per assigned ticket. Keep the pulse question anonymous and separate. Leave an unknown outcome blank until the observation period closes.

```csv
team,pair,ticket_alias,assigned_workflow,status,manual_takeover,elapsed_min,author_min,review_min,repair_min,compute_usd,reopened_7d
```

## Three checks before more autonomy

1. Can a test reject a convincing wrong answer? Apply the [harness engineering case study][harness] to a small user journey. Run it on known-good code, a deliberate local defect and the repaired version. Keep final scenarios under a different owner. Two calls to the same model can share blind spots, even in separate sessions.
2. Can stale evidence approve a changed patch? Require fresh checks and [dismiss stale approvals][branch] in the destination repository. Separate workspaces help avoid the [upstream checkout desynchronization incident][incident]. A workspace alone is not a security boundary.
3. Could a build modify its own judge? Keep credentials and trusted policy outside the candidate process. Follow [GitHub's Actions security guidance][security] on minimal permissions and untrusted checkouts. Test the stop path and investigate unexplained passes before adding unattended operations.

[factory]: https://github.com/coleam00/ai-software-factory/tree/3c696c853f519da20459e91fc52c1112c5d262f8
[pack]: https://github.com/coleam00/ai-software-factory/blob/3c696c853f519da20459e91fc52c1112c5d262f8/template/factory/pack.json
[policy]: https://github.com/coleam00/ai-software-factory/blob/3c696c853f519da20459e91fc52c1112c5d262f8/template/factory/WORKFLOW_POLICY.md
[incident]: https://github.com/coleam00/ai-software-factory/blob/3c696c853f519da20459e91fc52c1112c5d262f8/docs/incidents.md
[ether]: https://www.ether.dev/blogs/introducing-ether/
[autora]: https://github.com/AutoResearch/autora/tree/fc5cc3ea213a5f097c72eeaf3a16016f8065acd5
[karpathy]: https://github.com/karpathy/autoresearch
[gh]: https://docs.github.com/en/copilot/how-tos/copilot-on-github/use-copilot-agents/kick-off-a-task
[symphony]: https://github.com/openai/symphony
[spec]: https://github.com/openai/symphony/blob/be10a1b79df723d6d7612b5651c8522704dafb2e/SPEC.md
[field]: https://www.microsoft.com/en-us/research/publication/the-effects-of-generative-ai-on-high-skilled-work-evidence-from-three-field-experiments-with-software-developers/
[metr]: https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/
[follow]: https://metr.org/blog/2026-02-24-uplift-update/
[dream]: https://hci.stanford.edu/publications/2018/dreamteam/zhou_sharon_dreamteam.pdf
[ai]: https://dora.dev/research/2025/dora-report/
[space]: https://www.microsoft.com/en-us/research/publication/the-space-of-developer-productivity-theres-more-to-it-than-you-think/
[dora]: https://dora.dev/guides/dora-metrics/
[harness]: https://openai.com/index/harness-engineering/
[branch]: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches
[security]: https://docs.github.com/en/actions/reference/security/secure-use

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
