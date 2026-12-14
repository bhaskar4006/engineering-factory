"""Catalog tests use synthetic metadata and local JSON only."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from tools import catalog


EXAMPLE = Path(__file__).resolve().parents[1] / "examples/catalog/catalog.json"


def fixture():
    return {
        "schema": 1,
        "domains": [{"id": "platform", "owner": "org/platform"}],
        "systems": [{"id": "cart", "domain": "platform", "owner": "team-cart"}],
        "repositories": [{"repo": "Example/checkout", "system": "cart",
                          "owner": "team-cart", "revision": "a" * 40}],
        "packages": [
            {"id": "core", "owner": "team-cart", "repo": "Example/checkout",
             "root": "src/core", "depends_on": [], "contract": "api.md", "test": "tests/cart.py"},
            {"id": "ui", "owner": "team-cart", "repo": "Example/checkout",
             "root": ".", "depends_on": ["core"], "contract": "app.md", "test": "tests/ui.py"},
        ],
    }


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data).encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def includes(path, sha):
    return {"schema": 1, "imports": [{"path": path, "sha256": sha}]}


class CatalogTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "catalog.json"
        self.data = fixture()

    def test_offline_nested_sample_and_transitive_impact(self):
        result = catalog.impact(EXAMPLE, "greeter")
        self.assertEqual(result, catalog.locate(EXAMPLE, "example/checkout", "examples/greeter/src/greeter.py"))
        self.assertEqual(result["catalog_sha256"], hashlib.sha256(EXAMPLE.read_bytes()).hexdigest())
        self.assertEqual(result["owner"], "team-welcome")
        self.assertEqual(result["revision"], "a" * 40)
        self.assertEqual(result["warnings"], [])
        self.assertEqual(result["cycles"], [])
        self.assertEqual([(x["id"], x["distance"]) for x in result["consumers"]],
                         [("receipt-view", 1), ("welcome-api", 1), ("checkout-web", 2), ("storefront", 3)])
        self.assertEqual([x["id"] for x in result["dependencies"]], ["text-utils", "unicode-data"])
        self.assertEqual(result["consumers"][-1]["repo"], "example/storefront")
        self.assertEqual(result["dependencies"][0]["revision"], "c" * 40)
        self.assertEqual(result["consumers"][0]["test"], "views/receipt/tests/contract.py")

    def test_cli_modes(self):
        for command in [["impact", str(EXAMPLE), "greeter"],
                        ["locate", str(EXAMPLE), "example/checkout", "examples/greeter/src/greeter.py"],
                        ["check", str(EXAMPLE)]]:
            buf = StringIO()
            with redirect_stdout(buf):
                self.assertEqual(catalog.main(command), 0)
            result = json.loads(buf.getvalue())
            if command[0] == "check":
                self.assertEqual(result["packages"], 10)
                self.assertEqual(result["repositories"], 4)
            else:
                self.assertEqual(result["package"], "greeter")
        with redirect_stderr(StringIO()):
            self.assertEqual(catalog.main(["impact", str(EXAMPLE), "unknown"]), 2)

    def test_longest_path_on_component_boundary(self):
        self.data["packages"].append(dict(self.data["packages"][0], id="deep", root="src/core/x"))
        loaded = catalog.validate(self.data)
        for name, expected in [("src/core/x/t.py", "deep"), ("src/core/file.py", "core"),
                               ("src/core-other/app.py", "ui"), ("README.md", "ui")]:
            self.assertEqual(catalog.locate_of(loaded, "EXAMPLE/CHECKOUT", name)["package"], expected)
        for name in ("../x", "/abs", "lib/../x", "lib//foo", ".git/config", "x\\y", "lib/*.ts", "x\ny"):
            with self.assertRaises(ValueError):
                catalog.locate_of(loaded, "example/checkout", name)
        with self.assertRaisesRegex(ValueError, "No catalog package"):
            catalog.locate(EXAMPLE, "example/checkout", "unmapped.py")

    def test_missing_metadata_visible_to_reviewer(self):
        first, second = self.data["packages"]
        first["owner"] = "unassigned"
        del first["test"]
        del first["contract"]
        second["depends_on"] = []
        self.data["repositories"].append(dict(self.data["repositories"][0], repo="org/no-package"))
        loaded = catalog.validate(self.data)
        warnings = " ".join(loaded["warnings"])
        for notice in ("Unassigned packages", "No known internal links", "Missing test",
                       "Missing contract", "Repositories without packages"):
            self.assertIn(notice, warnings)
        self.assertIsNone(catalog.impact_of(loaded, "core")["test"])

    def test_cycles_terminate_and_impact_excludes_subject(self):
        first, second = self.data["packages"]
        first["depends_on"] = ["ui"]
        self.data["packages"].append(dict(second, id="outside", root="api", depends_on=["core", "ui"]))
        result = catalog.impact_of(catalog.validate(self.data), "core")
        self.assertEqual(result["cycles"], [["core", "ui"]])
        self.assertEqual([v["id"] for v in result["consumers"]], ["outside", "ui"])
        self.assertEqual([v["id"] for v in result["dependencies"]], ["ui"])
        self.assertIn("cyclic", " ".join(result["warnings"]))

    def test_strong_components_against_pairwise_reachability(self):
        rng = random.Random(26)
        for size in range(2, 35):
            names = list(range(size))
            edges = {a: [b for b in names if a != b and rng.random() < 0.13] for a in names}
            reverse = {b: [a for a in names if b in edges[a]] for b in names}
            reachable = {a: {a, *edges[a]} for a in names}
            for via in names:
                for source in names:
                    if via in reachable[source]:
                        reachable[source].update(reachable[via])
            groups = {tuple(b for b in names if b in reachable[a] and a in reachable[b])
                      for a in names}
            expected = sorted(list(group) for group in groups if len(group) > 1)
            self.assertEqual(catalog.components(edges, reverse), expected)

    def test_deep_graph_never_relies_on_recursion(self):
        sample = self.data["packages"][0]
        self.data["packages"] = [dict(sample, id=f"p{i}", root=f"src/p{i}",
                                      depends_on=[] if i == 0 else [f"p{i - 1}"]) for i in range(2000)]
        result = catalog.impact_of(catalog.validate(self.data), "p0")
        self.assertEqual(result["consumers"][-1]["distance"], 1999)
        self.data["packages"].append(sample)
        with self.assertRaises(ValueError):
            catalog.validate(self.data)

    def test_reject_bad_records_and_links(self):
        cases = [("domains", "id", "Bad"), ("systems", "domain", "none"),
                 ("systems", "system", "extra"), ("repositories", "system", []),
                 ("repositories", "repo", "a/.."), ("repositories", "repo", "org/name.git"),
                 ("repositories", "repo", "https://example.com"), ("repositories", "revision", "HEAD"),
                 ("repositories", "revision", "0" * 40), ("packages", "repo", "example/unknown"),
                 ("packages", "root", "../other"), ("packages", "owner", "a b"),
                 ("packages", "depends_on", ["unknown"]), ("packages", "depends_on", ["core"]),
                 ("packages", "depends_on", ["ui", "ui"]), ("packages", "depends_on", [False]),
                 ("packages", "depends_on", "ui"), ("packages", "contract", "/tmp/file"),
                 ("packages", "test", "sh -c 'run'"), ("packages", "postinstall", "command")]
        for table, field, value in cases:
            with self.subTest(table=table, field=field), patch.dict(self.data[table][0], {field: value}):
                with self.assertRaises(ValueError):
                    catalog.validate(self.data)
        for change in ({"schema": True}, {"schema": 2}, {"extra": []}, {"packages": []},
                       {"packages": "bad"}, {"imports": [{"path": "other.json"}]}):
            with self.assertRaises(ValueError):
                catalog.validate(self.data | change)

    def test_duplicate_definitions_fields_roots_and_repo_casing(self):
        for section in catalog.LIMITS:
            bad = deepcopy(self.data)
            bad[section].append(bad[section][0])
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                catalog.validate(bad)
        with patch.dict(self.data["packages"][1], {"root": "SRC/CORE"}):
            with self.assertRaisesRegex(ValueError, "Ambiguous"):
                catalog.validate(self.data)
        self.data["repositories"].append(dict(self.data["repositories"][0], repo="example/checkout"))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            catalog.validate(self.data)
        self.root.write_text('{"schema":1, "schema":2}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            catalog.load(self.root)

    def test_raw_pins_bind_nested_bytes(self):
        child = self.root.parent / "child.json"
        leaf = self.root.parent / "leaf.json"
        last = write(leaf, self.data)
        middle = write(child, includes("leaf.json", last))
        initial = write(self.root, includes("child.json", middle))
        self.assertEqual(catalog.load(self.root)["catalog_sha256"], initial)
        leaf.write_bytes(leaf.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            catalog.load(self.root)
        write(child, includes("leaf.json", hashlib.sha256(leaf.read_bytes()).hexdigest()))
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            catalog.load(self.root)
        new = write(self.root, includes("child.json", hashlib.sha256(child.read_bytes()).hexdigest()))
        self.assertNotEqual(initial, new)
        self.assertEqual(catalog.load(self.root)["catalog_sha256"], new)

    def test_bad_imports_and_duplicate_fragments(self):
        for path in ("/absolute.json", "https://host/pkg.json", "../other.json", "dir/../other.json",
                     "x.txt", "missing.json", "a\\b.json", "no//path.json"):
            write(self.root, includes(path, "a" * 64))
            with self.assertRaises(ValueError):
                catalog.load(self.root)
        child = self.root.parent / "child.json"
        digest = write(child, self.data)
        repeated = includes("child.json", digest)
        repeated["imports"] *= 2
        write(self.root, repeated)
        with self.assertRaisesRegex(ValueError, "Repeated"):
            catalog.load(self.root)
        write(self.root, includes("child.json", "wrong-pin"))
        with self.assertRaises(ValueError):
            catalog.load(self.root)
        link = self.root.parent / "alias.json"
        link.symlink_to(child)
        write(self.root, includes("alias.json", digest))
        with self.assertRaisesRegex(ValueError, "symbolic"):
            catalog.load(self.root)
        with self.assertRaises(ValueError):
            catalog.load(link)

    def test_file_and_import_limits(self):
        previous = self.data
        for index in range(10):
            name = f"layer{index}.json"
            previous = includes(name, write(self.root.parent / name, previous))
        write(self.root, previous)
        with self.assertRaisesRegex(ValueError, "depth"):
            catalog.load(self.root)
        with patch("tools.catalog.TOTAL_BYTES", 150):
            with self.assertRaisesRegex(ValueError, "byte limit"):
                catalog.load(self.root)
        self.root.write_bytes(b" " * (catalog.FILE_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "byte limit"):
            catalog.load(self.root)


if __name__ == "__main__":
    unittest.main()
