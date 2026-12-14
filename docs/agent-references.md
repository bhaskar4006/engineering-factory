# Choosing how agents build a change

[Research appendix](appendix.md) · [Developer quickstart](../README.md)

A design is easier to challenge while it is still a sketch. Agree on a short description of the outcome and give an independent reviewer a chance to write the acceptance check before the builder starts. When several implementations could satisfy that check, compare them within a fixed budget. A straightforward repair can go directly to its test.

The five projects below solve different parts of the problem. We inspected their published instructions and source code at the linked revisions. This comparison makes no claim about relative speed or success rates. None is a required dependency of the pilot.

## What to borrow and when to switch

| Source | Evidence in the project | Decision for this factory |
| --- | --- | --- |
| [Mike Helmick's design-process][design] | Its [build process][build] starts from an approved feature design and plan, checks each draft against its parent and reviews the whole stack. Its [review rubric][review] includes compatibility, factoring and readability. | Adopt lightweight sizing, a decision record and a release-level check. Use the Claude Code plugin directly if that is the team's environment and it needs stacked PR management. A small local fix needs a short contract. |
| [Karpathy's autoresearch][karpathy] | A mutable training program competes against a baseline with a [fixed evaluator][evaluator] and a five-minute training budget. Trials record kept, discarded and crashed attempts. | Apply the method to measurable work such as assigning independent CI checks. Bound the total number of trials, freeze the score and reserve fresh cases. The upstream training task and its indefinite trial loop are a poor fit for product changes. |
| [Superpowers][superpowers] | A fresh implementer works from a narrow brief. Task review checks the spec and quality. A final review covers interactions. It allows [batching similar edits][batching] and specifies a [bounded repair process][fix]. | Use its review pattern when several tasks form one feature. Split work only when it has separate judgment or test needs. A new agent per trivial edit wastes context, review time and spend. |
| [Aider architect mode][aider] | The architect can ask for confirmation before a separate editing pass. The editor receives the proposed changes with a cleared conversation history and may use a different model. | A good workstation option when an engineer wants to discuss the approach and control edits interactively. A separate editor still needs a correctness check. Avoid adding another model pass until design mistakes justify it. |
| [OpenHands Software Agent SDK][oh] | Its examples register specialist agents with specified tools, support [Docker workspaces][docker] and expose [confirmation policies][policy]. | Consider the SDK when jobs need stateful tool sessions across many files. First fund runner maintenance, isolation, approvals, telemetry and teardown. Simple source replacements can stay with the existing tool-free model calls. |

## An operating pattern for two teams

The following are suggested responsibilities. The [runbook](runbook.md) and [parallel guide](parallel.md) describe the executable checks and manual steps.

1. A domain owner defines success. For a bounded change, state one user-visible result, a behavior that must survive and a rollback. For a feature spanning teams, document the public contract, how old and new versions coexist and which owner can stop rollout. Settle expensive-to-reverse decisions before dispatch. The upstream [rollout checklist][rollout] is a useful prompt.
2. A technical lead assigns the smallest independent slice. Name exact files, dependencies, tests and an owner. If two changes share a contract, stabilize it first. Parallelize only when neither task changes an input the other needs.
3. A builder proposes, a runner measures. Keep policy, prices, acceptance scenarios and publication credentials outside the builder's editable inputs. Require evidence of the original failure, a passing candidate and preserved behavior. Keep a failed attempt visible in the record.
4. Reviewers challenge different risks. Give one reviewer the behavioral contract and another the operating concerns, including compatibility and rollback. Separate contexts can still share model blind spots. A human reviews the diff and an owner exercises the complete release in staging.
5. A lead chooses whether to invest further. If most rejected candidates misunderstood the goal, improve the design brief. If reviewers catch behavior the checks missed, extend the harness. If several correct candidates are slow, run a [measured experiment](experiments.md). Include failures, human rework and [usage cost](cost.md) in the decision.

### A concrete example

Team A owns a service that returns display names. Team B owns a client that caches them. A request to show “Guest” for blank names leaves one important decision open. Should the API change its stored value, or should only the client change its display?

Choose display-only when existing clients must keep the original data. Have the service owner supply unchanged responses for a nonbreaking space, a padded name and a missing field. Give the client builder just the rendering change. The integration reviewer should exercise a cached response from the previous version and confirm that no normalized name is written back. One test at that boundary can be more valuable than another generated patch. The [local comparison](comparison.md) illustrates the narrower whitespace problem with ten implementations, eight of them faulty.

[design]: https://github.com/mikehelmick/design-process/blob/fee6100520cc448717dd8fb405404d0c8c17c25c/skills/design/SKILL.md
[build]: https://github.com/mikehelmick/design-process/blob/fee6100520cc448717dd8fb405404d0c8c17c25c/skills/build/SKILL.md
[review]: https://github.com/mikehelmick/design-process/blob/fee6100520cc448717dd8fb405404d0c8c17c25c/skills/review/SKILL.md
[rollout]: https://github.com/mikehelmick/design-process/blob/fee6100520cc448717dd8fb405404d0c8c17c25c/skills/design/references/rollout-checklists.md
[karpathy]: https://github.com/karpathy/autoresearch/blob/228791fb499afffb54b46200aca536f79142f117/program.md
[evaluator]: https://github.com/karpathy/autoresearch/blob/228791fb499afffb54b46200aca536f79142f117/prepare.py
[superpowers]: https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/subagent-driven-development/SKILL.md
[batching]: https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/subagent-driven-development/references/batching.md
[fix]: https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/subagent-driven-development/references/fix-loop.md
[aider]: https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/architect_coder.py
[oh]: https://github.com/OpenHands/software-agent-sdk/blob/fc1719954702f65c97f9eb8d36fc93f5d3b88e57/examples/01_standalone_sdk/42_file_based_subagents.py
[docker]: https://github.com/OpenHands/software-agent-sdk/blob/fc1719954702f65c97f9eb8d36fc93f5d3b88e57/examples/02_remote_agent_server/02_convo_with_docker_sandboxed_server.py
[policy]: https://github.com/OpenHands/software-agent-sdk/blob/fc1719954702f65c97f9eb8d36fc93f5d3b88e57/openhands-sdk/openhands/sdk/security/confirmation_policy.py

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
