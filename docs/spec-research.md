# Choosing a requirements workflow and a repository map

[Research appendix](appendix.md) · [Developer quickstart](../README.md)

The most useful line in a specification is often the example that changes the design. Choose a case that would fail today and one that must keep working. Record the decision where the next engineer will look for it.

Keep a living specification for shared behavior. Add a plan across repositories when a decision crosses an ownership, compatibility or release boundary. The sources below informed these recommendations. Teams can adopt the practices with the tools they already use.

## Interview for decisions

Matt Pocock’s [grill-me][matt-grill-me] now delegates to [grilling][matt-grilling]. That skill groups *all* currently independent questions, recommends an answer to each and defers questions that depend on an earlier answer. [Grill with docs][matt-grill-with-docs] adds a [domain glossary and decision records][matt-domain-modeling]. GitHub Spec Kit’s [clarify step][kit-clarify] instead asks one question at a time, up to five per session, then records residual risks.

Use the dependency order and limit the batch. Have the engineer check facts against permitted sources before the interview. A text-only interviewer should flag missing evidence. Ask one blocker first, or up to three independent questions, then wait. Give a reversible recommendation, the alternative and the observation that would change the choice. Record explicit decisions separately from suggestions. When time runs out, unresolved compatibility, safety or rollback questions stay open.

Example. Should a blank display name produce a fallback only when rendered, or also change stored data? Recommend a display-only fallback to preserve existing records and simplify rollback. If the requirement is consistent output across multiple clients, identify which layer owns formatting before choosing where to implement it.

| After the owner decides | Example acceptance evidence |
|---|---|
| R1. Empty and whitespace-only strings display as Guest | Exercise the empty string, a tab and a nonbreaking space. Verify at least one fails on the old revision. |
| R2. All other names retain their original spacing | Check that `" Ada "` keeps both spaces. A blanket trim would violate R2. |
| R3. Formatting has no storage side effects | In a service with persistence, assert no write occurs. Keep missing fields and nulls explicitly undecided until the API owner defines them. |

The [local comparison](comparison.md) illustrates why the counterexample matters. Stronger acceptance checks caught eight deliberately faulty changes in both runners. This small synthetic exercise measures those checks, with no evidence about relative model quality.

## Pick one durable specification

| Change | Practice to borrow | Cost or limit |
|---|---|---|
| Reversible fix within a known contract | A short issue, preserved behavior, regression test and rollback. Link to the current contract. | A full design packet can take longer to review than the fix. |
| Evolving an existing capability | [OpenSpec][openspec-concepts] separates current behavior from a proposal, capability deltas, design and tasks. Reconcile and archive accepted deltas after verification. | Concurrent edits to the same requirement need [explicit reconciliation][openspec-team-workflow]. Assign one owner for the resulting contract. |
| New capability or coordinated migration | Borrow [Spec Kit’s][kit-README] principles, specification, plan and task sequence. Use its [analysis checklist][kit-analyze] to find conflicts and coverage gaps. | A text match between a task and a requirement cannot prove runtime behavior. Require a named test and result for each critical example. |

For shared behavior, link the durable contract to each release plan by stable requirement ID and revision. Include the consumer and provider test, reviewed commit, staged observation and rollback owner. Keep the approved behavior in one place. Use a short [architecture decision record][adr] for a consequential tradeoff that future maintainers might otherwise revisit.

[Birgitta Böckeler’s field report][fowler] describes disproportionate effort on small tasks and agents skipping instructions. It compares versions of Kiro, Spec Kit and Tessl from 2025. Treat it as practitioner evidence, with no controlled speed comparison or evaluation of these current revisions.

## Compose a portfolio without widening access

Start with a reviewed index pointing to service-owned descriptors. A repository may implement several components and a system may span repositories. The [local catalog](catalog.md) uses pinned local imports and package-level `depends_on` relationships. Each descriptor must appear once. Model richer API relationships separately as adoption grows.

| Question | Representation | Check |
|---|---|---|
| What belongs here? | Portfolio → domain → system → component, with references to the implementing repository, revision and path. | Reject containment cycles and conflicting pins. Give a shared package one definition and reference its ID from multiple consumers. |
| Who answers for it? | One accountable owner per component or contract, with affected reviewers listed separately. | Ownership is informational. Verify permissions and actual approvals independently. |
| What could break? | Typed edges for API providers, consumers, libraries and resources. | Walk both directions. Mark direct and indirect users. Runtime cycles can exist. Track visited nodes and report incomplete coverage. |
| What ships first? | Explicit prerequisites between independently reversible changes. | Reject a cyclic rollout and split it into compatible steps. The [release planner](release.md) schedules tickets for one repository. |

This follows the [Backstage system model][backstage_model], [relations][backstage_rel] and [descriptor format][backstage_fields]. A parent Location can point to child descriptors. For a bigger catalog, allow only [trusted sources][backstage_security], resolve reviewed revisions, restrict paths and give each agent only the approved subset. An inaccessible dependency is unknown. Never infer that a missing entry means no consumers. GitHub’s [CODEOWNERS][codeowners] accepts either owner on the same rule. Where both teams must approve, verify distinct required approvals on the current revision separately.

Migration example. Introduce an optional response field while serving existing clients. Verify old and new consumers against that provider. Release readers that tolerate absence, observe adoption, then schedule removal of the old field separately. Delay removal until old clients have retired and rollback remains safe. [Pact’s version matrix][pact_deploy] can check recorded compatibility with a target environment when deployment records and verification results are current. Staging still needs to exercise the end-to-end journey.

## When to add infrastructure

- One repository or a small group can use local files. [Spec Kit monorepo members][kit-mono] have independent projects and numbering. Qualify IDs with the owning component. For shared plans, [OpenSpec Stores][openspec-multi] are beta. Its [Worksets][openspec-worksets] open folders together and broaden context. The inspected version disables Claude Code and Codex terminal openers.
- Many independently changing systems benefit from searchable ownership, reverse dependency queries and stale descriptor alerts. Introduce Backstage when those lookups justify operating a catalog. Generate a [C4 landscape][c4_land] for navigation, then [context and container views][c4] where engineers need detail. Keep diagrams derived from the same model.
- Builds requiring coordinated checkouts can pin commits with [Git submodules][gitmodules] or compose nested [Android Repo manifests][repo_manifest]. Use a catalog alone for discovery. Checking out everything expands the material available to a coding agent.

Pilot on comparable changes. Record clarification time, requirement-driven rework, escaped incompatibilities and reviewer minutes per accepted change. Compare by risk class against the previous workflow. Keep added steps where they catch failures or reduce rework enough to justify the review cost.

[adr]: https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions
[backstage_fields]: https://backstage.io/docs/features/software-catalog/descriptor-format/
[backstage_model]: https://backstage.io/docs/features/software-catalog/system-model/
[backstage_rel]: https://backstage.io/docs/features/software-catalog/well-known-relations/
[backstage_security]: https://backstage.io/docs/overview/threat-model/
[c4]: https://c4model.com/diagrams
[c4_land]: https://c4model.com/diagrams/system-landscape
[codeowners]: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners
[fowler]: https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html
[gitmodules]: https://git-scm.com/docs/gitsubmodules
[kit-README]: https://github.com/github/spec-kit/blob/425e9b14305d3e19547f36b9371c849c96fe6a74/README.md
[kit-analyze]: https://github.com/github/spec-kit/blob/425e9b14305d3e19547f36b9371c849c96fe6a74/templates/commands/analyze.md
[kit-clarify]: https://github.com/github/spec-kit/blob/425e9b14305d3e19547f36b9371c849c96fe6a74/templates/commands/clarify.md
[kit-mono]: https://github.com/github/spec-kit/blob/425e9b14305d3e19547f36b9371c849c96fe6a74/docs/how-to/monorepo.md
[matt-domain-modeling]: https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/engineering/domain-modeling/SKILL.md
[matt-grill-me]: https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/productivity/grill-me/SKILL.md
[matt-grill-with-docs]: https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/engineering/grill-with-docs/SKILL.md
[matt-grilling]: https://github.com/mattpocock/skills/blob/8497ce434abe59d36dc159ef47d46b4f84912c4f/skills/productivity/grilling/SKILL.md
[openspec-concepts]: https://github.com/Fission-AI/OpenSpec/blob/288182470c89874d098609396b98ce129ff4d4ab/docs/concepts.md
[openspec-multi]: https://github.com/Fission-AI/OpenSpec/blob/288182470c89874d098609396b98ce129ff4d4ab/docs/stores-beta/user-guide.md
[openspec-team-workflow]: https://github.com/Fission-AI/OpenSpec/blob/288182470c89874d098609396b98ce129ff4d4ab/docs/team-workflow.md
[openspec-worksets]: https://github.com/Fission-AI/OpenSpec/blob/288182470c89874d098609396b98ce129ff4d4ab/docs-lab/multi-repo/worksets.md
[pact_deploy]: https://docs.pact.io/pact_broker/can_i_deploy
[repo_manifest]: https://gerrit.googlesource.com/git-repo/+/HEAD/docs/manifest-format.md

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
