# Give an agent a map of several repositories

[All guides](README.md) · [First lesson](tutorial.md) · [Install in one project](../INSTALL.md) · [Find a skill or agent](tutorial.md#open-the-instructions)

An idea may start in the checkout application and depend on a library owned by another team. Give the assistant a map once you know the change crosses that boundary. For a single application, start in its own repository.

For the Factory itself, [AGENTS.md](../AGENTS.md), [.claude/CLAUDE.md](../.claude/CLAUDE.md) and the [reading map](../llms.txt) point to the commands, their limits and the installer.

A meta-repository holds a small index of what each service owns and what depends on it. The code, contracts and tests stay with their teams. You can keep this index in an existing private engineering repository.

## Try the map before creating one

Imagine the greeting changes from a blank name to “Guest.” Which screens could change? From a trusted Factory checkout, run these local commands with Python 3.11+.

```sh
python3 -IB tools/catalog.py check examples/catalog/catalog.json
python3 -IB tools/catalog.py locate examples/catalog/catalog.json example/checkout examples/greeter/src/greeter.py
python3 -IB tools/catalog.py impact examples/catalog/catalog.json greeter
```

1. Check reads the [sample index](../examples/catalog/catalog.json). It describes two domains, four systems, four repositories and ten packages.
2. Locate finds the closest package root for the file. Here that’s [greeter](../examples/catalog/commerce/checkout.json), owned by `team-welcome`.
3. Impact gives the same package view when you already know the name. Look for the two direct consumers, `receipt-view` and `welcome-api`.

```text
           ┌─→ receipt-view ─┐
greeter ───┤                 ├─→ checkout-web ─→ storefront
           └─→ welcome-api ──┘
```

An arrow points from a provider to a consumer. A direct consumer is one step away. The storefront is three steps away. Both paths meet at checkout, so one end-to-end test there can be valuable. [Explore the interactive map](architecture.md).

The example is synthetic. The catalog reader checks the index and imported file hashes. It never clones a repository or proves the listed revision, test or contract exists. A missing link in the index can hide a real caller.

## Give the assistant one assignment

Use regular agent chat for the catalog commands. Start with a read-only question.

```text
Use the reviewed examples/catalog/catalog.json in Engineering Factory.
If the greeting for an empty name changes to Guest, which packages should
we check? Find the owner, direct consumers and one end-to-end test.
Separate catalog evidence from guesses. Do not fetch or change other repos.
```

A useful answer names the owners, identifies the shared checkout path and flags unverified contracts. If the operator already prepared a [change packet](spec.md), the separate [factory-map skill](tutorial.md#map) reads that packet. It takes a report directory as input. It cannot crawl your repositories.

## Adapt the pattern to your team

Start with [one reviewed catalog](catalog.md#build-a-real-catalog). A small private repository might look like this.

```text
engineering-map/
  AGENTS.md
  catalog.json
  checkout/
    catalog.json
  fulfillment/
    catalog.json
```

Keep the team’s source revision, owner, dependencies, contract path and test path in the catalog. Update imported file hashes with the corresponding domain changes. Add a short note to the existing project instructions if the team agrees. For example, use this text.

```text
Start with catalog.json. Match a requested repository and file to its package.
Name the revision, owner, direct consumers, test and anything uncertain.
Before relying on a test path, verify it in the approved source checkout.
If the revision differs, report the mismatch. Keep other repositories read-only
unless the user explicitly includes them. Follow each project's own instructions.
```

[Discovery](discovery.md) can draft parts of the map from selected npm, Python and Go manifests. For Java, AWS and event-driven systems, record missing boundaries with the owners. Queue consumers, configuration and generated clients often need a human check.

Keep context small. Give each investigation the relevant package, decision and test. When an edit is authorized, use [one worktree per change](sessions.md). Keep your internal map private. The public Factory contains only sample data.
