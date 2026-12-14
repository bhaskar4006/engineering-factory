# Which callers would a package map miss?

You are changing a provider interface. A release map leads you to every service that depends on it, yet a workflow test that runs only during development can still break. Finding that test before the change reaches review is the reason for this comparison.

We ran [manifest discovery](../docs/discovery.md) on two public project layouts. All reads used local Git objects. We did not install the packages, run their scripts or infer actual production usage.

| Snapshot | Package roots | Proposed direct links | Additional matches for inspection |
|---|---:|---:|---:|
| Eight AutoRA repositories, Python | 8 | 8 | 6 optional |
| One Archon workspace, JavaScript | 19 | 56 | 6 development |

- **AutoRA.** The umbrella package names two direct packages in this sample. Five extensions appear only in extras. Another optional link goes from the BMS package to the synthetic-data package. Ask which extras the application actually installs. Test the selected combinations.
- **Archon.** The workspace root lists four internal development dependencies. The script API also names the paths package, and workflows names the providers package. For a provider change, inspect the workflow tests even if the runtime graph omits that link.

We checked all eight Python manifests with `packaging.requirements.Requirement` and normalized package names independently. For Archon we read all 19 JSON manifests and enumerated internal names by section. Both checks excluded self-links and counted a pair once even if several declarations named it. The production scanner needs only the standard library.

The earlier [scanner](https://github.com/bhaskar4006/engineering-factory/blob/0a68c1e29b2c222d07861b069ad25c33a2bd4613/discover.py) reported gaps by section. The new review file names all twelve additional matches. Both generated `catalog.json` files stayed byte-for-byte identical to the previous results. These observations test name matching within the selected repositories. They do not establish dependency completeness, compatibility or which packages ship.

We also generated a synthetic repository with 300 npm manifests totaling 7,196,354 bytes. Each had one direct dependency, 770 unrelated names and either 0, 1, 99, 100, 101 or 298 local development references. The same names appeared as peer references. The scanner preserved all 300 direct edges, combined duplicate sections, returned 10,000 distinct questions and flagged the 100 consumers above the limit without partial lists. A 301st manifest stopped discovery before any output. For a large draft, [filter by the package you changed](../docs/discovery.md#what-might-the-dependency-graph-miss).

## Inspect the snapshots

Use the repository names and full revisions linked below with [the local scan command](../docs/discovery.md). Run the eight AutoRA checkouts together, then Archon on its own. The AutoRA set is a sample across repositories. No synchronized release is implied.

| Project | Revision | Manifest |
|---|---|---|
| coleam00/Archon | [3ff489a](https://github.com/coleam00/Archon/tree/3ff489a92c783f4fe9858537c7610b59b6e953b9) | [Workflows](https://github.com/coleam00/Archon/blob/3ff489a92c783f4fe9858537c7610b59b6e953b9/packages/workflows/package.json) |
| AutoResearch/autora | [fc5cc3e](https://github.com/AutoResearch/autora/tree/fc5cc3ea213a5f097c72eeaf3a16016f8065acd5) | [Python](https://github.com/AutoResearch/autora/blob/fc5cc3ea213a5f097c72eeaf3a16016f8065acd5/pyproject.toml) |
| AutoResearch/autora-core | [5aa08d2](https://github.com/AutoResearch/autora-core/tree/5aa08d217d7ab24da4d334e4671e37712768e90a) | [Python](https://github.com/AutoResearch/autora-core/blob/5aa08d217d7ab24da4d334e4671e37712768e90a/pyproject.toml) |
| AutoResearch/autora-experimentalist-inequality | [9a80b1b](https://github.com/AutoResearch/autora-experimentalist-inequality/tree/9a80b1ba55aa8630ea02212ad8dd1d95c23db4ae) | [Python](https://github.com/AutoResearch/autora-experimentalist-inequality/blob/9a80b1ba55aa8630ea02212ad8dd1d95c23db4ae/pyproject.toml) |
| AutoResearch/autora-experimentalist-novelty | [d1931c5](https://github.com/AutoResearch/autora-experimentalist-novelty/tree/d1931c5409bac262559e343eb3c25fef12180bcb) | [Python](https://github.com/AutoResearch/autora-experimentalist-novelty/blob/d1931c5409bac262559e343eb3c25fef12180bcb/pyproject.toml) |
| AutoResearch/autora-experimentalist-uncertainty | [21d4a29](https://github.com/AutoResearch/autora-experimentalist-uncertainty/tree/21d4a292159f416e01f95662ca02889cd786a140) | [Python](https://github.com/AutoResearch/autora-experimentalist-uncertainty/blob/21d4a292159f416e01f95662ca02889cd786a140/pyproject.toml) |
| AutoResearch/autora-synthetic | [d04b439](https://github.com/AutoResearch/autora-synthetic/tree/d04b4391444f000d9f3fb6038d8d2b9c7953a270) | [Python](https://github.com/AutoResearch/autora-synthetic/blob/d04b4391444f000d9f3fb6038d8d2b9c7953a270/pyproject.toml) |
| AutoResearch/autora-theorist-bms | [ce3d7ed](https://github.com/AutoResearch/autora-theorist-bms/tree/ce3d7edf707c54a12108700076d841c138086be1) | [Python](https://github.com/AutoResearch/autora-theorist-bms/blob/ce3d7edf707c54a12108700076d841c138086be1/pyproject.toml) |
| AutoResearch/autora-theorist-bsr | [cdbf04f](https://github.com/AutoResearch/autora-theorist-bsr/tree/cdbf04f2fb3712924826ba283152fc459ee21f6e) | [Python](https://github.com/AutoResearch/autora-theorist-bsr/blob/cdbf04f2fb3712924826ba283152fc459ee21f6e/pyproject.toml) |
