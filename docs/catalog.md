# Find the owner and consumers of a change

The first person who notices a bug may work several teams away from the package that needs to change. A small, reviewed index can take them directly to its owner and the people who use it.

Keep code, contracts and tests in their owning repositories. Split the index into domain files when teams need to review their own changes. Mirroring every reporting line in a separate repository would turn a reorganization into a chain of catalog edits.

The hierarchy answers who owns a package and where it lives. The dependency graph answers who could be affected. Release order belongs in a [separate plan](release.md). The [design comparison](spec-research.md) covers alternatives for larger organizations, coordinated checkouts and shared specifications.

## Try the example

Use Python 3.11 or newer from the harness root. These three commands read local JSON. They require no credentials or models.

```sh
python3 tools/catalog.py check examples/catalog/catalog.json
python3 tools/catalog.py locate examples/catalog/catalog.json example/checkout examples/greeter/src/greeter.py
python3 tools/catalog.py impact examples/catalog/catalog.json greeter
```

The [synthetic catalog](../examples/catalog/catalog.json) contains two domains, four systems, four repositories and ten packages. Repository names, revisions, ownership and relationships are illustrative. The loader never clones source or checks whether a named commit, contract or test exists.

A developer changing the blank-name fallback in `greeter` can trace the following review plan.

| Distance | Package | Evidence to request |
|---|---|---|
| Selected | `greeter` | Confirm the [contract](../examples/greeter/README.md), reproduce an empty name and preserve padding in a nonblank name. |
| 1 upstream | `text-utils` | Check how the library classifies blank characters. |
| 2 upstream | `unicode-data` | Confirm behavior against the pinned data revision. |
| 1 downstream | `receipt-view`, `welcome-api` | Ask both owners whether fallback formatting changes a visible contract. |
| 2 downstream | `checkout-web` | Run the combined receipt and welcome journey. This component receives both paths. |
| 3 downstream | `storefront` | Check the end-to-end user journey in staging and rehearse rollback. |

A reachable consumer deserves an impact decision. It may need no change. Record the reason, affected revision, reviewed example and test result in the specification. Ask the owner about jobs, events, mobile clients, generated SDKs and data exports invisible to static package metadata.

View the same index as a local map.

```sh
python3 tools/architecture.py --demo --package greeter --output reports/package-map.html
```

## Build a real catalog

Start with a private, self-contained JSON file. If you already have package manifests, [discovery](discovery.md) can produce a draft from selected local commits. Review the inferred links and owners. A minimal hand-written example follows. Replace the synthetic revision and team names before relying on it.

```json
{
  "schema": 1,
  "domains": [{"id": "commerce", "owner": "team-commerce"}],
  "systems": [{"id": "checkout", "domain": "commerce", "owner": "team-checkout"}],
  "repositories": [{
    "repo": "example/checkout",
    "system": "checkout",
    "owner": "team-checkout",
    "revision": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  }],
  "packages": [{
    "id": "greeter",
    "repo": "example/checkout",
    "owner": "team-welcome",
    "root": "examples/greeter",
    "contract": "examples/greeter/README.md",
    "test": "examples/greeter/tests/test_greeter.py",
    "depends_on": []
  }]
}
```

The one-package example triggers a warning because the catalog has no evidence of internal links. A warning is a request to verify coverage. An empty consumer list only describes the edges supplied by the operator.

- Hierarchy. Use distinct lowercase IDs within each level. Begin with a letter and use up to 64 letters, digits and hyphens. Each system belongs to one domain. Each repository has one primary system and one full, nonzero 40-character lowercase commit SHA. A system may span repositories. Use one primary classification for a shared repository and capture other relationships with package dependencies.
- Ownership. Use a team name or `organization/team`. Use `unassigned` to flag an unresolved owner in a draft. A catalog entry confers no access and records no actual approval.
- Scope. A package ID is unique across the index. Use one package per repository and root, consolidating a polyglot root when necessary. Set `root` to `.` for a repository-wide default. Nested packages take precedence on whole path segments. For example, `web/checkout` wins over `.` for `web/checkout/form.js`. Repository lookups ignore case. Paths are case-sensitive.
- Paths. Use exact POSIX-style relative paths. Paths allow up to 240 characters and 20 components. Avoid hidden components, glob syntax and parent traversal. Optional `contract` and `test` values name repository-relative files, including when they live outside the package. They are never executed. Missing fields trigger warnings. Route shared contracts explicitly when they span package boundaries.
- Graph. If A imports, calls or otherwise depends on B, list B in A's `depends_on`. Edges connect catalog package IDs. Model an external dependency only when its component is represented in this catalog. Confirm versions, runtime behavior and deployment state separately.

## Split metadata among teams

The sample [root](../examples/catalog/catalog.json) imports [commerce](../examples/catalog/commerce/catalog.json) and [platform](../examples/catalog/platform/catalog.json) using relative local paths and mandatory SHA-256 pins. In turn, commerce imports its [checkout descriptor](../examples/catalog/commerce/checkout.json) and storefront descriptor. Imported fragments can provide any subset of the four record lists or further imports. Every file carries `"schema": 1`. Include each descriptor exactly once. Refer to dependencies by package ID wherever they occur.

1. Have each owner publish the approved descriptor to a private local snapshot through your normal review process. Keep imported files beneath the parent descriptor. Remote URLs, symlinks and `..` are rejected.
2. Verify repository revisions in the source of record. Review the descriptor diff, including changes to owners, package boundaries, edges and evidence. Calculate the child file digest over its exact bytes.
3. Update only the matching import's `sha256` after review. Repeat from the changed leaf up to the root. Preserve line endings. Check the catalog again. The root `catalog_sha256` records the exact source snapshot. The [specification check](../tools/spec.py) separately fingerprints the selected package, linked packages and relevant dependency edges. It can therefore detect a changed consumer while allowing unrelated work elsewhere.
4. Treat a missing descriptor or invalid pin as an unresolved dependency. Restore a verified snapshot or escalate to the owner. A matching hash can establish byte identity, while the review process must establish authenticity and freshness.

For example, print a leaf digest without rewriting the parent.

```sh
python3 -c 'from pathlib import Path; import hashlib; print(hashlib.sha256(Path("examples/catalog/commerce/checkout.json").read_bytes()).hexdigest())'
```

## Interpret output and limits

`check` prints section counts, warnings, dependency cycles and the root hash. `impact` and `locate` return the same selected-package shape. Each direction lists a package once at its shortest distance, then sorts ties by package ID. The starting package is excluded from both traversals. Mutually dependent packages can appear in both directions. The `cycles` list contains groups of mutually reachable IDs, sorted alphabetically. It does not prescribe an upgrade order. Plan backward-compatible transitions for the entire group.

Warnings and cycles describe the full index. Warnings include unresolved owners, missing evidence paths, unused containers and packages without edges. CLI exit 0 means the catalog parsed, including any warnings. Exit 2 indicates invalid data or an unmapped selection. The loader rejects duplicate JSON keys, unknown fields, missing references, self-dependencies, ambiguous roots, repeated imports, stale pins and excessive size. Limits are 64 files including the root, eight import levels below it, 2 MiB per file, 8 MiB total, 128 domains, 256 systems, 512 repositories, 2,000 packages and 100 direct dependencies per package.

For Python callers use `catalog.load(path)` once, then `catalog.locate_of(loaded, repo, relative_file)` or `catalog.impact_of(loaded, package_id)`. For a single lookup, `catalog.locate(path, repo, relative_file)` and `catalog.impact(path, package_id)` perform the load. `catalog.validate(data)` checks a standalone draft in memory. Use the digest from the final file load for approvals. Keep private package names, ownership and source paths in approved environments. Share only the reviewed subset needed for a change.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
