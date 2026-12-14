"""Read-only discovery tests on disposable local Git object stores."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import catalog
from tools import discover as scan


def git(path, *args):
    env = {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_ALLOW_PROTOCOL": "", "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.check_output(
        ["git", "-C", str(path), "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
         "-c", "core.hooksPath=/dev/null", *args], env=env, text=True).strip()


def commit(repo, files):
    if not repo.exists():
        repo.mkdir()
        git(repo, "init", "--quiet", "--object-format=sha1")
    for relative, data in files.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
    git(repo, "add", "--all")
    return git(repo, "commit-tree", git(repo, "write-tree"), "-m", "fixture")


def package(name, **kw):
    return json.dumps(dict(name=name, **kw))


def fixture(root):
    """Two private clones as inputs, with a third-party and a deliberately unresolved alias."""
    a, b = root / "client", root / "libs"
    first = commit(a, {
        "package.json": package("site", dependencies={"@demo/text": "workspace:*", "ext": "^2.0",
                                                     "local": "file:../private"},
                                scripts={"preinstall": "DO-NOT-RUN"}, devDependencies={"tool": "1"}),
        "python/pyproject.toml": """[project]
name = "Client"
dependencies = ["fOo_bAr[extra]>=1.0", "optional; python_version<'3.9'"]
""",
        "go/go.mod": "module demo/client\nrequire (\n demo/svc v1.2.3\n demo/log v1.0 // indirect\n)\n",
        ".github/CODEOWNERS": "* @company/do-not-export",
        "node_modules/bad/package.json": package("do-not-export"),
        "vendor/other/go.mod": "module demo/vendor",
        "other/Cargo.toml": "[package]",
    })
    second = commit(b, {
        "utils/text/package.json": package("@demo/text", dependencies={"site": "^1.2.3"}),
        "cli/pyproject.toml": '[project]\nname = "foo-bar"',
        "go/go.mod": "module demo/svc\ngo 1.23\n",
    })
    return [("org/client", a, first), ("org/libs", b, second)]


class Repositories(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.out = self.base / "out"

    def run_cli(self, sources, target=None):
        args = []
        for name, root, sha in sources:
            args.extend(["--repo", name, str(root), sha])
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return scan.main([*args, "--out", str(target or self.out)])

    def test_cross_repo_and_schema(self):
        sources = fixture(self.base)
        self.assertEqual(0, self.run_cli(sources))
        path = self.out / "catalog.json"
        catalog_data = catalog.load(path)
        review = json.loads((self.out / "review.json").read_bytes())
        self.assertEqual(6, len(catalog_data["packages"]))
        self.assertTrue(all(p["owner"] == "unassigned" for p in catalog_data["packages"]))
        self.assertTrue(review["status"].startswith("DRAFT"))
        self.assertEqual([".github/CODEOWNERS"], review["repositories"][0]["codeowners_files"])
        self.assertEqual(1, len(review["cycles"]))
        self.assertEqual(4, sum(len(p["candidate_edges"]) for p in review["packages"]))
        for source, target in [("index.js", "utils/text"), ("python/run.py", "cli"),
                               ("go/run.go", "go")]:
            result = catalog.locate(path, "org/client", source)
            self.assertEqual([("org/libs", target)],
                             [(r["repo"], r["root"]) for r in result["dependencies"]])
        self.assertEqual(0, self.out.stat().st_mode & 0o077)
        for file in self.out.iterdir():
            self.assertEqual(0, file.stat().st_mode & 0o077)
            raw = file.read_text()
            for secret in ("do-not-export", "DO-NOT-RUN", "file:../private", str(self.base)):
                self.assertNotIn(secret, raw)
        second = self.base / "round2"
        self.assertEqual(0, self.run_cli(sources[::-1], second))
        self.assertEqual(path.read_bytes(), (second / "catalog.json").read_bytes())
        self.assertEqual((self.out / "review.json").read_bytes(), (second / "review.json").read_bytes())

    def test_java_and_aws_build_files_are_counted_as_gaps_without_parsing(self):
        repo = self.base / "orders"
        files = ["pom.xml", "settings.gradle", "sub/build.gradle.kts", "api/build.gradle",
                 "sub/settings.gradle.kts", "infra/cdk.json", "samconfig.toml", "a/samconfig.yaml", "b/samconfig.yml"]
        sha = commit(repo, {path: "verify-this-privately" for path in files} | {"other.yaml": "unrelated"})
        self.assertEqual(1, self.run_cli([("org/orders", repo, sha)]))
        raw = (self.out / "review.json").read_text()
        gaps = json.loads(raw)["repositories"][0]["gaps"]
        self.assertEqual(gaps["other build or workspace file, verify separately"], len(files))
        self.assertNotIn("verify-this-privately", raw)
        self.assertFalse((self.out / "catalog.json").exists())

    def test_exact_commit_no_replace_or_worktree_reads(self):
        repo = self.base / "mutable"
        old = commit(repo, {"package.json": package("pinned")})
        new = commit(repo, {"package.json": package("current")})
        git(repo, "replace", old, new)
        (repo / "package.json").write_text(package("dirty"))
        (repo / "pyproject.toml").write_text('[project]\nname="ignored"')
        before = {p: p.lstat().st_mtime_ns for p in repo.rglob("*")}
        data, details, _ = scan.discover([("org/pkg", repo, old.upper())])
        self.assertEqual(old, data["repositories"][0]["revision"])
        self.assertEqual([{"name": "pinned", "ecosystem": "npm"}], details["packages"][0]["names"])
        self.assertEqual(before, {p: p.lstat().st_mtime_ns for p in repo.rglob("*")})

    def test_no_filters_hooks_or_execution(self):
        repo = self.base / "trusted"
        sentinel = self.base / "executed"
        script = f"touch '{sentinel}'"
        rev = commit(repo, {"package.json": package("app", scripts={"install": script}),
                            ".gitattributes": "*.json filter=untrusted",
                            "setup.py": f"open('{sentinel}', 'w')"})
        hook = repo / ".git/hooks/post-checkout"
        hook.write_text(f"#!/bin/sh\n{script}\n")
        hook.chmod(0o700)
        git(repo, "config", "filter.untrusted.smudge", script)
        with patch("tools.discover.subprocess.Popen", wraps=subprocess.Popen) as popen:
            self.run_cli([("org/pkg", repo, rev)])
        for call in popen.call_args_list:
            command = call.args[0]
            self.assertIn("--no-lazy-fetch", command)
            self.assertIn("protocol.allow=never", command)
            self.assertIn("core.hooksPath=/dev/null", command)
            self.assertEqual("", call.kwargs["env"]["GIT_ALLOW_PROTOCOL"])
            self.assertFalse(call.kwargs.get("shell"))
        self.assertFalse(sentinel.exists())

    def test_skips_symlinks_submodules_archives_and_malformed_manifests(self):
        repo = self.base / "demo"
        base = commit(repo, {
            "package.json": package("valid"),
            ".secret/package.json": package("excluded"),
            "bad/package.json": '{"name":"bad","name":"bad2"}',
            "unsupported/pyproject.toml": "[tool.someformatter]",
            "large/package.json": b"x" * (scan.MAX_MANIFEST + 1),
            "broken/go.mod": b"\xff",
        })
        (repo / "link").mkdir()
        (repo / "link/package.json").symlink_to("../package.json")
        git(repo, "add", "link")
        git(repo, "update-index", "--add", "--cacheinfo", f"160000,{base},module")
        sha = git(repo, "commit-tree", git(repo, "write-tree"), "-m", "links")
        catalog_data, report, _ = scan.discover([("org/a", repo, sha)])
        self.assertEqual(["."], [p["root"] for p in catalog_data["packages"]])
        warnings = report["repositories"][0]["gaps"]
        self.assertEqual(1, warnings["submodule skipped"])
        self.assertEqual(1, warnings["non-regular manifest skipped"])
        self.assertEqual(7, sum(warnings.values()))

    def test_duplicates_polyglot_and_ambiguous_edges(self):
        root = self.base / "pc"
        sha = commit(root, {
            "package.json": package("root", dependencies={"lib": "latest", "root": "1"}),
            "pyproject.toml": '[project]\nname="polyglot"',
            "a/package.json": package("lib"),
            "b/package.json": package("lib"),
        })
        data, report, _ = scan.discover([("org/one", root, sha)])
        self.assertEqual(3, len(data["packages"]))
        self.assertEqual(1, len(report["duplicate_names"]))
        self.assertTrue(report["packages"][0]["verify_combined_root"])
        self.assertEqual({"ambiguous": 1, "self_or_same_root": 1}, report["packages"][0]["omitted"])
        self.assertTrue(all(not p["depends_on"] for p in data["packages"]))

    def test_go_replace_and_optional_dependency_not_asserted(self):
        repo = self.base / "overridden"
        revision = commit(repo, {
            "a/package.json": package("a", dependencies={"b": "1"}, optionalDependencies={"b": "2"}),
            "b/package.json": package("b"),
            "a/go.mod": "module org/a\nrequire org/b v1.0.0\nreplace org/b => ../z",
            "b/go.mod": "module org/b",
        })
        data, review, _ = scan.discover([("org/one", repo, revision)])
        self.assertFalse(any(p["depends_on"] for p in data["packages"]))
        self.assertTrue(review["repositories"][0]["gaps"])
        item = next(p for p in review["packages"] if p["root"] == "a")
        match, = item["review_only"]
        self.assertEqual((match["ecosystem"], match["name"], match["sections"]),
                         ("npm", "b", ["optionalDependencies"]))

    def test_feature_and_development_only_names_never_create_runtime_edges(self):
        repo = self.base / "optional"
        revision = commit(repo, {
            "pyproject.toml": """[project]
name = "client"
dependencies = ["common"]
[project.optional-dependencies]
internal-group = ["common[style]", "Add_On[web]>=1.0", "client[all]", "unselected"]
other = ["Add.On", "extras; python_version < '3.9'", "link @ https://example.invalid"]
""",
            "addons/pyproject.toml": '[project]\nname="add-on"',
            "core/pyproject.toml": '[project]\nname="common"',
            "extra/pyproject.toml": '[project]\nname="extras"',
            "linked/pyproject.toml": '[project]\nname="link"',
            "app/package.json": package("site", devDependencies={"tool": "workspace:*", "b": "file:../b"},
                                        peerDependencies={"tool": "^1.0", "ambiguous": "1", "site": "1"}),
            "tool/package.json": package("tool"),
            "b/package.json": package("b"),
            "x/package.json": package("ambiguous"),
            "y/package.json": package("ambiguous"),
        })
        graph, review, _ = scan.discover([("org/app", repo, revision)])
        detail = {p["root"]: p for p in review["packages"]}
        self.assertEqual([r["name"] for r in detail["."]["candidate_edges"]], ["common"])
        self.assertEqual(detail["."]["review_only"], [
            dict(ecosystem="python", name="add-on", target=detail["addons"]["id"],
                 sections=["optional-dependencies"])])
        self.assertEqual(detail["app"]["review_only"], [
            dict(ecosystem="npm", name="tool", target=detail["tool"]["id"],
                 sections=["devDependencies", "peerDependencies"])])
        self.assertEqual([p["depends_on"] for p in graph["packages"] if p["depends_on"]], [[detail["core"]["id"]]])
        for raw in ("file:../b", "https://example.invalid", "internal-group", "unselected", "workspace:*"):
            self.assertNotIn(raw, json.dumps([graph, review]))

    def test_optional_overflow_is_counted_without_suppressing_real_dependencies(self):
        repo = self.base / "overflow"
        revision = commit(repo, {
            "package.json": package("app", dependencies={"base": "1"}, devDependencies={"x": "1", "y": "1"}),
            **{name + "/package.json": package(name) for name in ("base", "x", "y")}
        })
        with patch.object(scan, "MAX_EDGES", 1):
            graph, review, _ = scan.discover([("org/app", repo, revision)])
        root = next(p for p in review["packages"] if p["root"] == ".")
        self.assertNotIn("review_only", root)
        self.assertEqual(root["omitted"]["too_many_review_only"], 2)
        self.assertEqual(len(next(p for p in graph["packages"] if p["root"] == ".")["depends_on"]), 1)

    def test_reject_output_inside_repo_and_existing_target(self):
        source = fixture(self.base)[0]
        alias = self.base / "alias"
        alias.symlink_to(source[1], target_is_directory=True)
        for path in (source[1] / "report", alias / "report", source[1] / ".git" / "report", self.base):
            with self.assertRaises(SystemExit):
                self.run_cli([source], path)
        self.assertFalse((source[1] / "report").exists())
        self.assertFalse((source[1] / ".git/report").exists())
        self.assertFalse((self.base / "catalog.json").exists())

    def test_all_registered_worktrees_are_protected_even_from_a_linked_checkout(self):
        name, root, head = fixture(self.base)[0]
        linked, peer = self.base / "linked", self.base / "peer checkout"
        for path in (linked, peer):
            git(root, "worktree", "add", "-q", "--detach", str(path), head)
        for path in (root, linked, peer):
            with self.assertRaises(SystemExit) as stopped:
                self.run_cli([(name, linked, head)], path / "private")
            self.assertEqual(2, stopped.exception.code)
            self.assertFalse((path / "private").exists())
        self.assertEqual(0, self.run_cli([(name, linked, head)]))

    def test_missing_objects_non_commits_bad_names_paths_or_revisions(self):
        name, root, sha = fixture(self.base)[0]
        blob = git(root, "rev-parse", f"{sha}:package.json")
        for bad in ("HEAD", "main", sha[:7], "--help", "0" * 40, "e" * 40, blob):
            with self.assertRaises(ValueError):
                scan.discover([(name, root, bad)])
        for bad in ("a", "github.com/owner/repo", "owner/x.git", "owner/.."):
            with self.assertRaises(ValueError):
                scan.discover([(bad, root, sha)])
        with self.assertRaisesRegex(ValueError, "checkout root"):
            scan.discover([(name, root / "go", sha)])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            scan.discover([(name, root, sha), (name.upper(), root, sha)])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            scan.discover([(name, root, sha), ("org/alias", root, sha)])

    def test_missing_blob_does_not_emit_partial_catalog(self):
        repo = self.base / "partial"
        commit(repo, {"package.json": package("tiny")})
        git(repo, "update-index", "--add", "--cacheinfo", f"100644,{'e' * 40},unset/go.mod")
        sha = git(repo, "commit-tree", git(repo, "write-tree", "--missing-ok"), "-m", "partial")
        with self.assertRaises(SystemExit):
            self.run_cli([("org/partial", repo, sha)])
        self.assertFalse(self.out.exists())

    def test_limits_fail_closed(self):
        sources = fixture(self.base)
        for name in ("MAX_TREE", "MAX_FILES", "MAX_TOTAL", "MAX_REPOS"):
            with self.subTest(limit=name), patch.object(scan, name, 1), self.assertRaises(SystemExit):
                self.run_cli(sources)
        self.assertFalse(self.out.exists())

    def test_no_supported_manifests_writes_review_only(self):
        repo = self.base / "none"
        rev = commit(repo, {"README.md": "hello"})
        self.assertEqual(1, self.run_cli([("org/no-packages", repo, rev)]))
        self.assertTrue((self.out / "review.json").is_file())
        self.assertFalse((self.out / "catalog.json").exists())


if __name__ == "__main__":
    unittest.main()
