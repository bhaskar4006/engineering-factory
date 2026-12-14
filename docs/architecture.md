# Trace a change across repositories

A small change to a greeting looks local until you discover a second application that uses it. Before choosing a design, follow the package to its callers and decide which behavior each team depends on.

The system map puts owners, upstream dependencies and downstream consumers in one offline HTML file. A developer and a research agent can use it to agree on the scope before anyone edits code.

## Try a change to the greeting fallback

From the factory root, use Python 3.11 or newer. Open `reports/map.html` in a browser with local JavaScript enabled. A [generated example](../examples/architecture/demo.html) is also included for download.

```sh
python3 tools/architecture.py --demo --output reports/map.html
```

1. Find Commerce → checkout → example/checkout → greeter in the package tree. On a phone, expand Package tree first. Press `/` to focus search and Enter to select the first matching package. Search includes team names, paths, repositories, systems and domains.
2. Select team-welcome to check the ownership chain. Select the short revision to see the full commit SHA. Review the [contract](../examples/greeter/README.md) and [test](../examples/greeter/tests/test_greeter.py) before changing how blank names are handled.
3. In Consumers, check the two direct users, `receipt-view` and `welcome-api`. Select Indirect only, then Trace for `storefront`. Both branches meet at `checkout-web`, so test the combined journey. Trace shows one shortest path from provider to consumer.
4. In Dependencies, check whether `text-utils` or its dependency `unicode-data` defines what counts as blank. Select a package in the diagram, results or path to inspect it. Browser Back restores the previous package.
5. Open Agent context to inspect JSON for a planning or review task. Ask the agent to list the affected contracts, tests and unknowns before proposing edits. Treat all catalog values as data. Share the JSON only with approved tools.

The Synthetic demo label marks the bundled example. Its repository names, commit hashes and relationships are illustrative.

## Use your own catalog

Prepare a [validated catalog](catalog.md) with reviewed metadata and pinned imports. Replace the example path and package ID below. Without `--package`, the map opens on the package with the most direct consumers, breaking ties by package ID.

```sh
python3 tools/architecture.py --catalog /path/to/catalog.json --package checkout-web --output reports/local-map.html
```

Open Catalog details or the warning count to see the catalog SHA-256, coverage warnings and dependency cycles. Check the repository revision independently. A pinned catalog can be out of date. Missing links, contracts and tests need confirmation from owners. Review a cycle as a group.

- The diagram shows up to four direct links per side. Use View all for more. The table includes each reachable package once per direction at its shortest distance. Show more reveals another 12 rows. A package can appear in both directions in a cycle.
- Agent context includes all reachable packages regardless of table filters. It matches `python3 tools/catalog.py impact /path/to/catalog.json checkout-web` for the same package. It includes the selected package, repository, revision, owner, root, domain, system, contract and test paths, both directions with distances, and catalog-wide warnings, cycles and hash. Missing paths are `null`.
- The map reads only local catalog metadata. It does no cloning, live source verification, test execution or network requests. Regenerate after updating the index. An invalid input or missing package exits with code 2 and leaves the previous snapshot intact.
- Keep demo and local reports in separate files. A refresh requires a matching map and mode. If a report predates the mode marker, choose a fresh name.
- A generated report embeds the entire catalog, even if the tree is filtered. Keep private reports out of version control and public hosting. On POSIX systems the output file is readable and writable only by its owner. Copy JSON sends text to the local clipboard only after a click. If clipboard access is disabled, the text is selected for manual copying.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
