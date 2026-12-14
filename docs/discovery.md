# Draft a catalog from local Git commits

A dependency that everyone on one team knows by heart can be invisible to a new engineer. Give `tools/discover.py` trusted local checkouts and it will draft a map of package roots and direct dependencies.

Have a developer review the map before using it to assess a change. Matching names can miss a real dependency or point to the wrong package.

The scanner reads npm, Python project and Go module declarations. It counts Maven, Gradle (including Kotlin), CDK and SAM settings files as gaps. For Java or AWS, [select a handler, test or configuration](portable.md) and confirm dependencies with the service owner. You can also [describe packages by hand](catalog.md).

## Try it

From the trusted factory checkout, use Python 3.11+ and a local Git that supports `--no-lazy-fetch` on Linux or macOS. The tests build temporary Git objects with synthetic manifests. They need no network, package installation or project build.

```bash
git --no-lazy-fetch --version
python3 -B -m unittest tests.test_discover
```

Supply the actual checkout roots and trusted repository names. Each input needs a full 40-digit commit ID that already exists locally. The following shell example first resolves two local HEADs. For a specific release, substitute the approved SHA for each command substitution.

```bash
APP=/path/to/storefront
LIB=/path/to/shared-library
APP_SHA=$(git --no-lazy-fetch --no-replace-objects -C "$APP" rev-parse --verify 'HEAD^{commit}')
LIB_SHA=$(git --no-lazy-fetch --no-replace-objects -C "$LIB" rev-parse --verify 'HEAD^{commit}')
DRAFT="$HOME/storefront-catalog-draft"

python3 -B tools/discover.py \
  --repo example/storefront "$APP" "$APP_SHA" \
  --repo example/shared-library "$LIB" "$LIB_SHA" \
  --out "$DRAFT" &&
  python3 -B tools/catalog.py check "$DRAFT/catalog.json"
```

Pass one `--repo` per checkout. For a monorepo use a single input. The output must be a new directory under an existing private parent outside the input checkouts and Git metadata. The CLI creates the directory with mode 0700 and files with mode 0600. Keep the outputs in approved storage. They include repository identities, revisions, package names, paths and dependency candidates.

- catalog.json uses the [catalog schema](catalog.md). The hierarchy starts with an `unclassified` domain and system. Every owner is `unassigned`. Package IDs combine a readable name and a hash of repository identity and root. Keep reviewed IDs stable if you rename or move code.
- review.json lists unsupported manifests, skipped counts, potential ownership files, package aliases, proposed edge evidence, unresolved counts, duplicate names, warnings and cycles. It omits raw manifest contents, dependency URLs and checkout locations. GitHub identities come from the command line. The CLI makes no remote identity check.

Exit 0 means a draft was written. Exit 1 means no supported named package was found, so only a review file is written. Exit 2 indicates an input, Git, limit or filesystem error. Disregard partial output after an error. Use a new destination for every attempt. Keep it outside all registered worktrees of the input repositories, including peer branches.

## Review by hand

1. Compare each commit with the intended release. Check out-of-scope directories, unsupported manifests and repos with zero detected packages. A root declaration can hide gaps in nested packages.
2. Replace the provisional domain and system. Inspect the listed CODEOWNERS files at the same revision and confirm current owners. The CLI detects file presence only. Add package `contract` and `test` paths where applicable.
3. For each `candidate_edges` entry, compare the declared name with workspace membership, actual resolution, lockfiles and the release version. Check the separate `review_only` matches for optional features or development tools in the release. Delete false positives and add missing links as appropriate. Verify the direction from consumer to dependency.
4. Review combined roots and cycles. The schema allows one package per repository root. Agree on ownership when several ecosystems share a directory. Resolve ambiguous names explicitly.
5. Rerun `tools/catalog.py check`, then test a file with known downstream consumers. For example, after replacing the sample path with a real one, run `python3 -B tools/catalog.py locate "$DRAFT/catalog.json" example/shared-library src/index.ts`. Investigate discrepancies before relying on the result. Keep private catalog files out of public issues, forks and logs.

## What might the dependency graph miss?

An optional extension or development tool can need a test even when the deployed service never imports it. Look for `review_only` under each consumer in `review.json`. Each match gives the ecosystem, package name, proposed target ID and manifest sections. Ask the owner whether the feature is installed or that tool runs in CI. Add the relevant consumer test to your plan when the answer is yes.

The scanner checks Python `optional-dependencies` and npm `devDependencies`, `peerDependencies` and `optionalDependencies`. It keeps simple declarations with one distinct local match. It skips self-references, ambiguous names, targets already linked directly and unsupported locators. Multiple sections for the same match appear together. More than 100 such matches on one package produce a count in `omitted.too_many_review_only` instead of a partial list.

Only the review file changes. No candidate from these sections enters `depends_on` or changes the map, release order or review rules. A missing match is inconclusive. See [the package comparison](../benchmarks/package-maps.md) for two real examples.

For a large draft, use the `package` ID from `tools/catalog.py locate` on the same draft. This optional query lists the consumers that may have extra tests to run. It also reports any packages that exceeded the review limit.

```sh
PACKAGE=pkg-example-service-0000000000  # Replace with the ID from your draft
python3 -I - "$DRAFT/review.json" "$PACKAGE" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as stream:
    rows = json.load(stream)["packages"]
if sys.argv[2] not in {p["id"] for p in rows}:
    raise SystemExit("Check the package ID and the draft")
for consumer in rows:
    if consumer["omitted"].get("too_many_review_only"):
        print("Check manifest manually", consumer["repo"], consumer["root"])
    for m in consumer.get("review_only", []):
        if m["target"] == sys.argv[2]:
            print(consumer["repo"], consumer["root"], ", ".join(m["sections"]))
PY
```

## What is detected

| Manifest | Candidate inference | Known gaps |
| --- | --- | --- |
| `package.json` | Named npm packages and common direct `dependencies`, including same-name `workspace:*` | Aliases, paths, URLs, dev, peer and optional dependencies are excluded. Workspace membership is unverified. |
| `pyproject.toml` | PEP 621 project name and simple direct requirements. Names normalize case and runs of dots, dashes and underscores. | Direct URLs, environment markers, optional or dynamic dependencies, tool-specific metadata and setup scripts need review. |
| `go.mod` | Common unquoted module names and direct single or grouped requirements | Indirect dependencies are excluded. Replacement or exclusion directives suppress module edges. Check `go.work` separately. |

Only a unique name match in the same ecosystem creates a proposed link. Third-party or unmatched names, ambiguous matches and self-links are omitted. Different manifests at the same root are combined and flagged. Case-colliding roots are skipped. More than 100 distinct targets on one package suppresses all of that package’s edges for manual review.

## Read boundary and limits

The command uses local `rev-parse`, `ls-tree` and raw `cat-file` reads. It ignores uncommitted files, replacement refs, hooks and checkout filters. Lazy retrieval and Git transport protocols are disabled. Missing objects stop the scan. It never runs package scripts, follows submodules, installs dependencies, builds code or writes inside input repositories.

Use trusted checkouts in a stable local directory. Hidden, unsupported, vendored `vendor` and `node_modules` paths are excluded. Manifest symlinks are skipped. Scope is limited to 1–16 checkouts, 16 MiB of tree listing per checkout, 300 eligible manifests total, 256 KiB per manifest, 8 MiB of aggregate manifest data and 15 seconds per Git read. The catalog must fit the schema’s 2 MiB file limit. Oversized individual manifests are reported and skipped. For larger estates, discover smaller groups and review cross-group dependencies explicitly before combining catalogs.

[All guides](README.md) · [First lesson](tutorial.md) · [Find a skill or agent](tutorial.md#open-the-instructions)
