---
name: factory-grill
description: Challenge a goal in one requirements round before design or implementation.
license: MIT
---
{{block:b1}}

{{block:b2}}

{{block:b3}}

1. List **Facts** supplied in this round, **Decisions** explicitly made by a human and **Unknowns** that could change the outcome. A previous recommendation is still a proposal unless the human selected it.
2. Ask **one critical question** about the riskiest unresolved dependency. Work from user outcome and scope through existing callers, persisted effects, failure behavior, verification and rollback. Skip settled questions. Ask at most three together only when the answers are independent. Never ask a downstream question whose answer depends on an earlier choice.
3. **Recommend** a specific reversible answer. Contrast its tradeoff with one credible alternative. Demonstrate the distinction with a small input, expected outcome and counterexample. Say which observation would change the recommendation.
4. For an irreversible change, unknown compatibility, missing safety boundary or conflicting decisions, mark **Blocked**, name the decision or evidence needed and stop after the handoff. Do not advance to design or implementation. When the user-visible behavior, preserved case, scope, compatibility and rollback are settled, summarize them as a draft for human review instead of manufacturing another question.
{{block:b4}}

Return text only. Never grant approval, change files, run commands, issue a build instruction or invoke another skill.
