# Draft a catalog from local Git commits

Use `discover.py` when you have trusted checkouts and want a starting map of package roots and direct dependencies. **A developer must review the draft before using it for change impact.** Matching package names can miss a real dependency or suggest one that resolves to a different package.

## Try it

From the trusted factory checkout, use Python 3.11+ and a local Git that supports `--no-lazy-fetch` on Linux or macOS. The tests build temporary Git objects with synthetic manifests. They need no network, package installation or project build.

```bash
git --no-lazy-fetch --version
python3 -B -m unittest test_discover
```

Supply the actual checkout roots and trusted repository names. Each input needs a full 40-digit commit ID that already exists locally. The following shell example first resolves two local HEADs. For a specific release, substitute the approved SHA for each command substitution.

```bash
APP=/path/to/storefront
LIB=/path/to/shared-library
APP_SHA=$(git --no-lazy-fetch --no-replace-objects -C "$APP" rev-parse --verify 'HEAD^{commit}')
LIB_SHA=$(git --no-lazy-fetch --no-replace-objects -C "$LIB" rev-parse --verify 'HEAD^{commit}')
DRAFT="$HOME/storefront-catalog-draft"

python3 -B discover.py \
  --repo example/storefront "$APP" "$APP_SHA" \
  --repo example/shared-library "$LIB" "$LIB_SHA" \
  --out "$DRAFT"

python3 -B catalog.py check "$DRAFT/catalog.json"
```

Pass one `--repo` per checkout. For a monorepo use a single input. The output must be a new directory under an existing private parent outside the input checkouts and Git metadata. The CLI creates the directory with mode 0700 and files with mode 0600. Keep the outputs in approved storage. They include repository identities, revisions, package names, paths and dependency candidates.

- **catalog.json** uses the [catalog schema](catalog.md). The hierarchy starts with an `unclassified` domain and system. Every owner is `unassigned`. Package IDs combine a readable name and a hash of repository identity and root. Keep reviewed IDs stable if you rename or move code.
- **review.json** lists unsupported manifests, skipped counts, potential ownership files, package aliases, proposed edge evidence, unresolved counts, duplicate names, warnings and cycles. It omits raw manifest contents, dependency URLs and checkout locations. GitHub identities come from the command line. The CLI makes no remote identity check.

Exit 0 means a draft was written. Exit 1 means no supported named package was found, so only a review file is written. Exit 2 indicates an input, Git, limit or filesystem error. Disregard partial output after an error. Use a new destination for every attempt. Keep it outside all registered worktrees of the input repositories, including peer branches.

## Review by hand

1. Compare each commit with the intended release. Check out-of-scope directories, unsupported manifests and repos with zero detected packages. A root declaration can hide gaps in nested packages.
2. Replace the provisional domain and system. Inspect the listed CODEOWNERS files at the same revision and confirm current owners. The CLI detects file presence only. Add package `contract` and `test` paths where applicable.
3. For each `candidate_edges` entry, compare the declared name with workspace membership, actual resolution, lockfiles and the release version. Delete false positives and add missing runtime, generated-client, cross-language, optional and test links as appropriate. Verify the direction from consumer to dependency.
4. Review combined roots and cycles. The schema allows one package per repository root. Agree on ownership when several ecosystems share a directory. Resolve ambiguous names explicitly.
5. Rerun `catalog.py check`, then test a file with known downstream consumers. For example, after replacing the sample path with a real one, run `python3 -B catalog.py locate "$DRAFT/catalog.json" example/shared-library src/index.ts`. Investigate discrepancies before relying on the result. Keep private catalog files out of public issues, forks and logs.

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
