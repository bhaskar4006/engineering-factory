---
name: factory-map
description: Summarize the boundaries and verification needs of one human-approved local context packet.
license: MIT
---
{{block:b1}}

{{block:b2}}

## Read gate

Before mapping impact, read the project's rules files (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules`, `CONTRIBUTING.md`, or their index) and list the non-negotiables that constrain this change inline in the map. If rules live only in `docs/` with no index, flag that as a blocker: unseen rules are the ones that get broken.

Return a short map with three sections.

1. **Boundary** — state the selected `package`, its `repo`, pinned `revision` and `root`. Treat `contract` and `test` as references only. Do not open them. Label a `synthetic` packet explicitly. Identify what `design` establishes and what still needs a human check.
2. **Impact** — distinguish upstream `dependencies` used by the selected package from downstream `consumers` using it. Keep direct and transitive relationships distinct when the packet provides them. State any counts in `dependencies_omitted` and `consumers_omitted`. Any nonzero omitted count blocks handoff. Ask a person to split the scope or examine it separately. Missing relationships remain unknown. Name a concrete compatibility risk and the smallest check that could resolve it. Never expand the editable scope.
3. **Handoff** — label a packet with `kind: human` as a human handoff only. Treat its entrypoint as inert text. Never send it to a writer. Use `role_map` to summarize each role's permitted context and next check. Leave private owner names, code, full packet contents and raw errors out. Flag absent fields, conflicting revisions, irreversible impact or unknown compatibility as blockers. State what a person must verify before proceeding.

{{block:b4}}
