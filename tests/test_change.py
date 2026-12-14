"""Offline peer handoff exercises. Only disposable Git repositories are modified."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import catalog
from tools import change
from tools import spec


def git(root, *args):
    env = {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_ALLOW_PROTOCOL": "", "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.check_output(
        ["git", "-C", str(root), "-c", "user.name=PrivatePerson", "-c", "user.email=test@example.invalid",
         "-c", "core.hooksPath=/dev/null", *args], text=True, env=env).strip()


def commit(root, files):
    for name, contents in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)
    git(root, "add", "--all")
    git(root, "commit", "--quiet", "--allow-empty", "-m", "private-subject")
    return git(root, "rev-parse", "HEAD")


class LocalReview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "checkout with spaces"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "main", "--object-format=sha1")
        self.base = commit(self.root, {"lib/id.ts": "export const id = () => 1",
                                      "service/main.go": "package main\nfunc main() {}\n"})
        self.index = self.home / "catalog.json"
        self.record = self.home / "receipt.json"
        self.decision = self.home / "decision.json"
        self.tree = dict(
            schema=1, domains=[dict(id="shop", owner="core")],
            systems=[dict(id="site", owner="core", domain="shop")],
            repositories=[dict(repo="org/shop", system="site", owner="core", revision=self.base),
                          dict(repo="org/clients", system="site", owner="core", revision="b" * 40)],
            packages=[
                dict(id="identity", repo="org/shop", owner="team-private", root="lib", depends_on=[],
                     test="tests/id.ts", contract="schemas/id.json"),
                dict(id="api", repo="org/shop", owner="svc", root="service", depends_on=["identity"]),
                dict(id="sdk", repo="org/clients", owner="tools", root="sdk", depends_on=["identity"]),
                dict(id="app", repo="org/clients", owner="mobile", root="app", depends_on=["api", "sdk"]),
                dict(id="other", repo="org/clients", owner="core", root="other", depends_on=[]),
            ])
        self.index.write_text(json.dumps(self.tree))
        self.options = dict(name="ORG/Shop", catalog_path=self.index)

    def cli(self, *args, error=False):
        out, err = StringIO(), StringIO()
        argv = ["--repo", str(self.root), "--base", self.base, *map(str, args)]
        with redirect_stdout(out), redirect_stderr(err):
            if error:
                with self.assertRaises(SystemExit) as stop:
                    change.main(argv)
                self.assertEqual(stop.exception.code, 2)
                self.assertEqual("", out.getvalue())
                return err.getvalue()
            self.assertEqual(0, change.main(argv))
        return out.getvalue()

    def review(self, **kwargs):
        self.index.write_text(json.dumps(self.tree))
        return change.inspect(self.root, self.base, **(self.options | kwargs))

    def test_go_branch_handoff_without_catalog(self):
        git(self.root, "switch", "-qc", "private-branch")
        head = commit(self.root, {"service/main.go": "package main\nfunc main() { println(42) }",
                                  "service/go.mod": "module example.invalid/service\n"})
        (self.root / "service/main.go").write_text("worktree-only")
        git(self.root, "add", "service/main.go")
        (self.root / "dirty.go").write_text("untracked")
        git(self.root, "config", "diff.external", "/missing/external-diff")
        git(self.root, "config", "diff.orderFile", "/missing/order")
        git(self.root, "config", "core.fsmonitor", "/missing/fsmonitor")
        before = {p: p.lstat().st_mtime_ns for p in self.root.rglob("*")}
        with patch.dict(os.environ, GIT_DIR="/unused", GIT_EXTERNAL_DIFF="/missing/diff"):
            text = self.cli()
            detail = self.cli("--details")
        self.assertEqual(before, {p: p.lstat().st_mtime_ns for p in self.root.rglob("*")})
        for word in (self.base, head, "2 paths", "dependencies", "No catalog", "reproducible", "Who could"):
            self.assertIn(word, text)
        self.assertNotIn("main.go", text)
        self.assertIn('"service/main.go"', detail)
        for secret in ("println", "dirty.go", "private-branch", "worktree-only", "private-subject"):
            self.assertNotIn(secret, detail)

    def test_branch_base_includes_provider_before_client_test(self):
        first = commit(self.root, {"service/welcome.go": "package welcome\n",
                                   "client/responses.json": "{}\n"})
        last = commit(self.root, {"client/welcome.test.mts": "export {};\n"})
        whole = self.cli("--details")
        for text in [self.base, last, "3 paths", "service/welcome.go", "client/responses.json",
                     "client/welcome.test.mts"]:
            self.assertIn(text, whole)
        parent_only = change.inspect(self.root, first, last)
        self.assertEqual(list(parent_only["paths"]), ["client/welcome.test.mts"])

    def test_topic_prompts_are_specific_to_instructions_and_manifest_paths(self):
        commit(self.root, {".claude/agents/factory-requirements-coach.md": "requirements",
                           "docs/requirements.md": "spec", "docs/lock-design.md": "concurrency",
                           "src/AGENTS.md": "read-only"})
        result = change.inspect(self.root, self.base)
        self.assertIn("agent instructions", result["topics"])
        self.assertNotIn("dependencies", result["topics"])
        self.assertIn("Who can invoke", str(result["questions"]))
        for path in ("requirements", "requirements.txt", "requirements-dev.in", "requirements/test.txt",
                     "service/requirements.ci.txt", "server/go.mod", "package-lock.json", "yarn.lock",
                     "build.gradle.kts", "nuget/packages.lock.json", "app/pnpm-lock.yaml"):
            with self.subTest(path=path):
                self.assertIn("dependencies", change.topics({path: dict(before="100644", after="100644")}))

    def test_typescript_callers_and_private_record(self):
        head = commit(self.root, {"lib/id.ts": "export const id = () => 12345678"})
        result = self.review(head=head.upper(), receipt_path=self.record)
        self.assertEqual(result["coverage"], "mapped")
        self.assertEqual([("api", 1), ("sdk", 1), ("app", 2)],
                         [(p["id"], p["distance"]) for p in result["callers"]])
        self.assertIn("direct callers", str(result["questions"]))
        text = self.cli("--name", "org/shop", "--catalog", self.index)
        self.assertIn("3 other known callers", text)
        self.assertNotIn("team-private", text)
        details = self.cli("--name", "org/shop", "--catalog", self.index, "--details")
        self.assertIn("Touched identity team-private", details)
        self.assertIn("Caller 2 app mobile org/clients", details)
        data = json.loads(self.record.read_text())
        self.assertRegex(data.pop("observed_at"), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$")
        self.assertEqual(dict(schema=1, kind="local_change", repo="org/shop", base=self.base,
                              head=head, changed_paths=1, unmapped_paths=0, known_other_callers=3,
                              coverage="mapped", decision_link="absent"), data)
        self.assertEqual(0, self.record.stat().st_mode & 0o077)

    def test_move_across_package_roots_and_external_contract(self):
        (self.root / "lib/id.ts").rename(self.root / "service/id.ts")
        commit(self.root, {"schemas/id.json": "{}", "tests/id.ts": "test", "library/task.ts": "new"})
        result = self.review()
        self.assertEqual(result["counts"], {"D": 1, "A": 4})
        self.assertEqual(result["coedited"], ["api"])
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["unmapped"], 1)
        for path in ("lib/id.ts", "schemas/id.json", "tests/id.ts"):
            self.assertEqual(["identity"], result["paths"][path]["packages"])
        self.assertEqual(["api"], result["paths"]["service/id.ts"]["packages"])
        self.assertIn("removed paths", str(result["questions"]))
        self.assertIn("provider versions", str(result["questions"]))
        self.tree["packages"].append(dict(id="all", owner="ops", root=".", repo="org/shop", depends_on=[]))
        result = self.review()
        self.assertEqual(["all", "identity"], result["paths"]["tests/id.ts"]["packages"])
        self.assertEqual(["identity"], result["paths"]["lib/id.ts"]["packages"])
        self.assertEqual("mapped", result["coverage"])

    def test_submodule_symlink_mode_unusual_names_and_sensitive_files(self):
        path = self.root / "lib/id.ts"
        path.unlink()
        path.symlink_to("/missing/never-follow")
        git(self.root, "update-index", "--add", "--cacheinfo", f"160000,{self.base},vendor/sub")
        git(self.root, "update-index", "--chmod=+x", "service/main.go")
        git(self.root, "add", "lib/id.ts")
        git(self.root, "commit", "-qm", "special")
        git(self.root, "config", "diff.ignoreSubmodules", "all")
        result = self.review()
        self.assertEqual("T", result["paths"]["lib/id.ts"]["status"])
        self.assertEqual({"symlink", "submodule", "executable"}, set(result["topics"]))
        self.assertIn("submodule targets", str(result["questions"]))
        commit(self.root, {".github/workflows/build.yml": "private", "lib/auth.ts": "private",
                           "migrations/upgrade.sql": "private", "odd\n\x1b[31m.ts": "text"})
        text = self.cli("--details")
        for term in ("delivery", "access", "data or contract", "unusual", r"odd\n\u001b"):
            self.assertIn(term, text)
        for secret in ("never-follow", "\x1b", "private"):
            self.assertNotIn(secret, text)

    def test_detached_linked_worktree_and_exact_head(self):
        head = commit(self.root, {"lib/id.ts": "new"})
        linked = self.home / "linked"
        git(self.root, "worktree", "add", "-q", "--detach", str(linked), head)
        (linked / "ignored").write_text("dirty")
        commit(self.root, {"different.txt": "later"})
        self.assertEqual(change.inspect(self.root, self.base, head), change.inspect(linked, self.base))
        peer = self.home / "peer with spaces"
        git(self.root, "worktree", "add", "-q", "--detach", str(peer), head)
        for target in (peer, self.root):
            with self.assertRaisesRegex(ValueError, "outside"):
                change.inspect(linked, self.base, name="org/shop", receipt_path=target / "review.json")
            self.assertFalse((target / "review.json").exists())
        with patch.object(change, "current", side_effect=[head, self.base]), self.assertRaisesRegex(
                ValueError, "HEAD moved"):
            change.inspect(linked, self.base, name="org/shop", receipt_path=self.record)
        self.assertFalse(self.record.exists())

    def test_stored_history_ignores_replacement_refs_and_non_utf8_paths_are_escaped(self):
        name = os.fsdecode(b"service/odd-\xff.go")
        head = commit(self.root, {name: "unused fixture", "service/a.go": "package main"})
        git(self.root, "replace", self.base, head)
        result = self.review()
        self.assertEqual("partial", result["coverage"])
        self.assertEqual(1, result["unmapped"])
        self.assertEqual(sorted([name, "service/a.go"]), sorted(result["paths"]))
        self.assertIn(r"odd-\udcff.go", self.cli("--details"))
        self.assertNotIn("odd-", self.cli())

    def test_no_catalog_receipt_and_malformed_catalog(self):
        commit(self.root, {"service/auth.go": "package main"})
        text = self.cli("--name", "org/shop", "--receipt", self.record)
        self.assertIn("denied", text)
        data = json.loads(self.record.read_text())
        self.assertEqual("absent", data["coverage"])
        self.assertIsNone(data["known_other_callers"])
        self.assertIsNone(data["unmapped_paths"])
        self.index.write_text('{"schema": 1, "schema": 1}')
        error = self.cli("--name", "org/shop", "--catalog", self.index, error=True)
        self.assertIn("Invalid catalog", error)
        self.assertNotIn(str(self.home), error)
        self.assertIn("SHA-256", self.cli("--base", "c"*64, error=True))

    def test_branches_stale_and_unrelated_history(self):
        one = commit(self.root, {"one": "only on target"})
        git(self.root, "switch", "-qc", "topic", self.base)
        two = commit(self.root, {"two": "branch"})
        unrelated = git(self.root, "commit-tree", git(self.root, "write-tree"), "-m", "new root")
        git(self.root, "tag", "-a", "tagged", "-m", "tag")
        tag = git(self.root, "rev-parse", "refs/tags/tagged")
        for base, head in [(one, two), (two, one), (unrelated, two), (self.base, tag),
                           ("main", two), (self.base, "main"), (self.base, "--help"),
                           (self.base[:12], two), (self.base, two[:12]), (tag, two), ("0"*40, two)]:
            with self.subTest(base=base, head=head), self.assertRaises(ValueError):
                change.inspect(self.root, base, head, name="org/shop", receipt_path=self.record)
        self.assertFalse(self.record.exists())
        self.assertEqual(["two"], list(change.inspect(self.root, self.base)["paths"]))
        with self.assertRaises(ValueError):
            change.inspect(self.root / "lib", self.base)

    def test_linked_spec_only_covers_the_current_neighborhood(self):
        commit(self.root, {"lib/id.ts": "updated"})
        graph = catalog.load(self.index)
        doc = dict(decision="READY_FOR_PLAN", synthetic=False, questions=[],
                   catalog_sha256=graph["catalog_sha256"],
                   binding=dict(package="identity", spec_sha256="b" * 64, design_sha256="c" * 64,
                                impact_sha256=spec.factory.digest(spec.selected(graph, "identity")),
                                preserved_case=0, changed_case=1))
        self.decision.write_text(json.dumps(doc))
        self.tree["packages"][-1]["owner"] = "unrelated"
        self.assertEqual(self.review(decision=self.decision)["decision_link"], "scope_only")
        self.tree["packages"][-1]["depends_on"] = ["identity"]
        self.assertEqual(self.review(decision=self.decision)["decision_link"], "stale")
        self.tree["packages"][-1]["depends_on"] = []
        discussion = doc | dict(decision="DISCUSS", questions=["private"])
        self.decision.write_text(json.dumps(discussion))
        self.assertEqual(self.review(decision=self.decision)["decision_link"], "discuss")
        different = discussion | dict(binding=doc["binding"] | dict(package="api"))
        self.decision.write_text(json.dumps(different))
        self.assertEqual(self.review(decision=self.decision)["decision_link"], "stale")
        self.decision.write_text(json.dumps(doc))
        commit(self.root, {"uncovered": "also changed"})
        self.assertEqual(self.review(decision=self.decision)["decision_link"], "stale")
        self.decision.write_text(json.dumps(doc | dict(decision="DISCUSS", questions=["private"])))
        self.assertEqual(self.review(decision=self.decision)["decision_link"], "stale")
        for invalid in [dict(synthetic=True), dict(other="field"), dict(decision="AUTHOR_ELIGIBLE"),
                        dict(binding={}), dict(questions=["private"])]:
            self.decision.write_text(json.dumps(doc | invalid))
            with self.assertRaises(ValueError):
                self.review(decision=self.decision)

    def test_human_contract_links_context_only_and_rejects_mixed_decisions(self):
        commit(self.root, {"service/main.go": "package main\nfunc main() { println(10) }\n"})
        service = self.tree["packages"][1]
        service.update(contract="service/API.md", test="service/main_test.go")
        self.index.write_text(json.dumps(self.tree))
        graph = catalog.load(self.index)
        doc = spec.read(spec.HUMAN_SAMPLE)
        design = spec.read(spec.HUMAN_DESIGN) | dict(entrypoint="server.HandleGreeting")
        template = spec.template(graph, "api", design)
        for field in (*spec.QUESTIONS, "compatibility", "reviewed_by", "preserved_case", "changed_case"):
            template[field] = doc[field]
        template["consumer_checks"] = {"app": "Validate a previous client against the current contract."}
        outcome = spec.review(template, design, graph)
        self.assertEqual("READY_FOR_HANDOFF", outcome["decision"])
        outcome.pop("context")
        outcome["synthetic"] = False
        self.decision.write_text(json.dumps(outcome))
        self.assertEqual("handoff_scope", self.review(decision=self.decision)["decision_link"])
        text = self.cli("--name", "org/shop", "--catalog", self.index, "--decision", self.decision)
        self.assertIn("Human handoff scope matches", text)
        for invalid in (dict(synthetic=True), dict(kind="python"), dict(decision="READY_FOR_PLAN")):
            self.decision.write_text(json.dumps(outcome | invalid))
            with self.assertRaises(ValueError):
                self.review(decision=self.decision)
        self.decision.write_text(json.dumps(outcome))
        self.tree["packages"][2]["depends_on"].append("api")
        self.assertEqual("stale", self.review(decision=self.decision)["decision_link"])

    def test_stale_coverage_unknowns_and_cycles(self):
        commit(self.root, {"lib/id.ts": "new"})
        self.tree["packages"][0]["depends_on"] = ["app"]
        result = self.review()
        self.assertTrue(result["cycle"])
        self.assertEqual(3, len(result["callers"]))
        self.tree["repositories"][0]["revision"] = "a" * 40
        result = self.review(receipt_path=self.record)
        self.assertEqual("stale", result["coverage"])
        self.assertIsNone(result["callers"])
        receipt = json.loads(self.record.read_text())
        self.assertIsNone(receipt["known_other_callers"])
        self.assertIsNone(receipt["unmapped_paths"])
        with self.assertRaises(ValueError):
            self.review(name="org/elsewhere")

    def test_empty_delta_receipt_and_output_boundaries(self):
        commit(self.root, {})
        self.assertIn("No committed path changes", self.cli())
        with self.assertRaises(ValueError):
            self.review(receipt_path=self.record)
        commit(self.root, {"new": "added"})
        self.assertIn("Supply --name", self.cli("--receipt", self.record, error=True))
        self.assertIn("--catalog", self.cli("--decision", self.decision, error=True))
        linked = self.home / "link"
        linked.symlink_to(self.root / "lib")
        self.record.symlink_to(self.home / "should-not-exist")
        for dest in [self.root / "new.json", self.root / ".git/new.json", linked / "new.json",
                     self.index, self.record]:
            with self.subTest(dest=dest), self.assertRaises(ValueError):
                self.review(receipt_path=dest)
        self.assertFalse(self.record.exists())
        self.assertFalse((self.root / "lib/new.json").exists())
        result = self.review()
        self.assertEqual(result["unmapped"], 1)
        self.assertIsNone(result["callers"])

    def test_malformed_and_capped_observations(self):
        for raw in (b"?", b"bad\0", b"bad\0file\0", b"bad\0file"):
            with self.assertRaises(ValueError):
                change.parse(raw)
        commit(self.root, {"x": "x", "y": "y"})
        for attr in ("MAX_PATHS", "MAX_BYTES"):
            with patch.object(change, attr, 1), self.assertRaises(ValueError):
                self.review(receipt_path=self.record)
        self.assertFalse(self.record.exists())


if __name__ == "__main__":
    unittest.main()
