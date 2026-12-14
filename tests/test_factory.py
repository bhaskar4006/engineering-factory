"""Offline contract tests for the builder, independent decisions and publishing gates."""
import base64
import copy
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, MagicMock

import factory as f


class Harness(unittest.TestCase):
    def setUp(self):
        self.cfg = f.policy(f.ROOT / "pilot.json")
        self.files = {n: (f.ROOT / n).read_text() for n in self.cfg["files"]}
        self.files[f.SAMPLE] = 'def greet(name: str) -> str:\n    return f"Hello, {name}!"\n'
        self.issue = {"title": "Blank names", "body": f.EXAMPLE, "state": "open",
                      "labels": [{"name": "factory:ready"}]}
        self.repo = {"full_name": self.cfg["repo"], "private": True}
        self.branch = {"commit": {"sha": "base", "commit": {"tree": {"sha": "old"}}}}
        self.writes = []
        self.commit = "c" * 40
        branch = "factory/issue-1"
        self.ref = dict(ref="refs/heads/" + branch, object=dict(type="commit", sha=self.commit))
        self.draft = dict(number=31, draft=True, state="open",
                          head=dict(repo=self.repo, ref=branch, sha=self.commit),
                          base=dict(repo=self.repo, ref=self.cfg["base"], sha="base"),
                          html_url="https://github.com/" + self.cfg["repo"] + "/pull/31")
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.out = Path(self.folder.name) / "run"
        self.changes = {f.SAMPLE: f.FIX}
        proxy = patch.object(f, "api", side_effect=self.api)
        proxy.start()
        self.addCleanup(proxy.stop)
        self.snap = f.snapshot(self.cfg, 1)

    def api(self, repo, route, data=None):
        self.assertEqual(repo, self.cfg["repo"])
        if data:
            self.writes.append((route, data))
            return {"/git/trees": {"sha": "b" * 40}, "/git/commits": {"sha": self.commit},
                    "/git/refs": self.ref, "/pulls": self.draft}[route]
        if route.startswith("/git/blobs/"):
            body = self.files[route.removeprefix("/git/blobs/")]
            return {"encoding": "base64", "content": base64.b64encode(body.encode()).decode()}
        if route.startswith("/pulls?"):
            return []
        return {"": self.repo, "/issues/1": self.issue, "/issues/2": {"state": "open"},
                "/branches/main": self.branch,
                "/git/trees/old?recursive=1": {"truncated": False, "tree": [
                    dict(path=n, mode="100644", size=len(v), sha=n) for n, v in self.files.items()]}}[route]

    def evidence(self):
        with patch.object(f, "model", return_value={"pass": True, "reason": "ok"}) as model:
            ev = f.assemble(self.cfg, self.snap, self.changes, self.out, host=True)
            self.assertEqual(model.call_count, 2)
            self.assertNotEqual(model.call_args_list[0].args[1], model.call_args_list[1].args[1])
        return ev

    def publish(self, ev, diff=None):
        actual = (self.out / "change.diff").read_bytes()
        with patch.object(f, "verify") as verify:
            url = f.publish(self.cfg, ev, f.digest(ev), actual if diff is None else diff)
            verify.assert_called_once()
        return url

    def test_draft_contract(self):
        ev = self.evidence()
        self.assertEqual(self.publish(ev), self.draft["html_url"])
        self.assertEqual([r for r, _ in self.writes],
                         ["/git/trees", "/git/commits", "/git/refs", "/pulls"])
        self.assertEqual(self.writes[0][1]["base_tree"], "old")
        self.assertEqual(self.writes[1][1]["parents"], ["base"])
        self.assertEqual(self.writes[2][1]["ref"], "refs/heads/factory/issue-1")
        self.assertTrue(self.writes[3][1]["draft"])
        self.assertNotIn(f.FIX, self.writes[3][1]["body"])

    def test_ambiguous_writes_stop_once_and_report_only_safe_recovery_details(self):
        ev = self.evidence()
        for route in ("/git/refs", "/pulls"):
            for response in (subprocess.TimeoutExpired(["gh"], 60), f.Stop("sensitive error"),
                             KeyboardInterrupt(), None, {}):
                self.writes.clear()
                def interrupted(repo, path, data=None):
                    result = self.api(repo, path, data)
                    if path != route:
                        return result
                    if isinstance(response, BaseException):
                        raise response
                    return response
                with self.subTest(route=route, response=response), patch.object(f, "api", interrupted):
                    with self.assertRaises(f.Stop) as stopped:
                        self.publish(ev)
                    msg = str(stopped.exception)
                    for term in (self.cfg["repo"], "factory/issue-1", self.commit, "before retrying"):
                        self.assertIn(term, msg)
                    self.assertNotIn("sensitive error", msg)
                    self.assertEqual([r for r, _ in self.writes],
                                     ["/git/trees", "/git/commits", "/git/refs"]
                                     + (["/pulls"] if route == "/pulls" else []))

    def test_no_pr_request_after_mismatched_ref_or_commit(self):
        ev = self.evidence()
        original = self.ref
        for wrong in (dict(ref="refs/heads/main"),
                      dict(object=dict(type="tag", sha=self.commit)),
                      dict(object=dict(type="commit", sha="a" * 40))):
            self.writes.clear()
            self.ref = original | wrong
            with self.assertRaisesRegex(f.Stop, "No PR requested"):
                self.publish(ev)
            self.assertEqual(self.writes[-1][0], "/git/refs")
        self.writes.clear()
        self.commit = "0" * 40
        with self.assertRaisesRegex(f.Stop, "No branch requested"):
            self.publish(ev)
        self.assertEqual(self.writes[-1][0], "/git/commits")

    def test_only_exact_draft_and_canonical_link_can_start_tracking(self):
        ev = self.evidence()
        good = self.draft
        for key, bad in (("head.sha", "a" * 40), ("base.sha", "changed"),
                         ("head.ref", "other"), ("base.ref", "staging"),
                         ("head.repo", dict(full_name="other/private")),
                         ("base.repo", dict(full_name="other/private")),
                         ("number", True), ("number", 33), ("draft", "false"),
                         ("state", "closed"), ("draft", False),
                         ("html_url", "https://other.invalid/sensitive"),
                         ("html_url", good["html_url"] + "/files")):
            self.draft = copy.deepcopy(good)
            self.writes.clear()
            parent, _, field = key.rpartition(".")
            (self.draft[parent] if parent else self.draft)[field] = bad
            with self.subTest(key=key), self.assertRaisesRegex(f.Stop, "Draft creation unconfirmed") as error:
                self.publish(ev)
            self.assertNotIn("sensitive", str(error.exception))
            self.assertEqual(self.writes[-1][0], "/pulls")

    def test_drift_and_stale_approvals(self):
        ev = self.evidence()
        with self.assertRaises(f.Stop):
            f.publish(self.cfg, ev, "wrong", b"")
        with self.assertRaisesRegex(f.Stop, "Diff changed"):
            self.publish(ev, b"other")
        self.issue["body"] += "\n"
        with self.assertRaisesRegex(f.Stop, "Inputs changed"):
            self.publish(ev)
        self.issue["body"] = f.EXAMPLE
        self.branch["commit"]["sha"] = "new-base"
        with self.assertRaisesRegex(f.Stop, "Inputs changed"):
            self.publish(ev)
        self.assertFalse(self.writes)

    def test_incomplete_or_simulated_evidence(self):
        ev = self.evidence()
        for mod in ({"mode": "demo"}, {"reviews": {}}, {"checks": ev["checks"][:2]}):
            with self.assertRaises(f.Stop):
                self.publish(ev | mod)
        self.assertFalse(self.writes)

    def test_wrong_but_plausible(self):
        bad = f.FIX.replace("{name}", "{name.strip()}")
        with self.assertRaisesRegex(f.Stop, "changed nonblank"):
            f.verify(self.cfg, self.snap, {f.SAMPLE: bad}, True)

    def test_missing_value_labels_and_padded_names_are_literal(self):
        for value in ("Anonymous", "-", "Unknown", "N/A", "\u00a0李\u00a0", "e\u0301"):
            bad = f.FIX.replace("not name.strip()", f"not name.strip() or name == {value!r}")
            with self.subTest(name=value), self.assertRaisesRegex(f.Stop, "changed nonblank"):
                f.verify(self.cfg, self.snap, {f.SAMPLE: bad}, True)

    def test_no_tests(self):
        with patch.object(f, "run_check", return_value=(0, "Ran 0 tests in 0s")):
            with self.assertRaisesRegex(f.Stop, "No positive"):
                f.verify(self.cfg, self.snap, self.changes)

    def test_holdout_must_reproduce(self):
        with patch.object(f, "run_check", side_effect=[(0, "Ran 1 test in 0s"), (0, "green")]):
            with self.assertRaisesRegex(f.Stop, "base acceptance"):
                f.verify(self.cfg, self.snap, self.changes)

    def test_no_public_or_redirected_repo(self):
        self.repo["private"] = False
        with self.assertRaises(f.Stop):
            f.snapshot(self.cfg, 1)
        self.repo.update(private=True, full_name="other/project")
        with self.assertRaises(f.Stop):
            f.snapshot(self.cfg, 1)

    def test_issue_gates(self):
        for update in ({"labels": []}, {"state": "closed"}, {"pull_request": {}},
                       {"labels": self.issue["labels"] + [{"name": "factory:hold"}]},
                       {"body": f.EXAMPLE.replace("None", "#2")},
                       {"body": "Team `b` · Planned files `elsewhere`\n" + f.EXAMPLE}):
            with self.subTest(update=update), patch.dict(self.issue, update), self.assertRaises(f.Stop):
                f.snapshot(self.cfg, 1)

    def test_deps(self):
        for invalid in ("None\n#1", "#1\n#3", "#0", "not yet", ""):
            with self.assertRaises(f.Stop):
                f.dependencies(f.EXAMPLE.replace("None", invalid))
        self.assertEqual(f.dependencies(f.EXAMPLE.replace("None", "#8, #12")), [8, 12])

    def test_path_policy(self):
        for v in ("/abs", "../wrong", ".git/config", "a/.env", "src/key.pem", "a//b",
                  "a/..", "src/credentials.json", "src/a\nb"):
            self.assertFalse(f.safe(v))
        for change in ({}, {"tests/a": "hello\n"}, {f.SAMPLE: self.files[f.SAMPLE]},
                       {f.SAMPLE: "text"}, {f.SAMPLE: "x\n" * 300}):
            with self.assertRaises(f.Stop):
                f.validate(self.cfg, self.snap, change)

    def test_reviewer_can_block(self):
        responses = [{"pass": True, "reason": "ok"}, {"pass": False, "reason": "missing"}]
        with patch.object(f, "model", side_effect=responses), patch.object(f, "verify", return_value=[]):
            with self.assertRaisesRegex(f.Stop, "missing"):
                f.assemble(self.cfg, self.snap, self.changes, self.out)
        self.assertFalse((self.out / "evidence.json").exists())

    def test_build_contract(self):
        replacement = dict(path=f.SAMPLE, content=f.FIX)
        with patch.object(f, "model", return_value={"files": [replacement]}) as model:
            self.assertEqual(f.build(self.cfg, self.snap), self.changes)
            self.assertNotIn(self.cfg["probe"], str(model.call_args))
        with patch.object(f, "model", return_value={"files": [replacement, replacement]}):
            with self.assertRaises(f.Stop):
                f.build(self.cfg, self.snap)

    def test_responses_request(self):
        message = dict(type="message", role="assistant", status="completed",
                       content=[dict(type="output_text", text='{"pass":true}')])
        response = MagicMock()
        output = [dict(type="reasoning", summary=[]), message]
        response.__enter__.return_value.read.return_value = json.dumps(dict(status="completed", output=output))
        with patch.dict(f.os.environ, {"OPENAI_API_KEY": "test"}), patch.object(
                f.urllib.request, "urlopen", return_value=response) as call:
            self.assertTrue(f.model("example", "review", {}, {"pass": {"type": "boolean"}})["pass"])
            data = json.loads(call.call_args.args[0].data)
            self.assertFalse(data["store"])
            self.assertNotIn("tools", data)
            self.assertTrue(data["text"]["format"]["strict"])

    def test_conflicting_or_incomplete_review_cannot_approve(self):
        part = dict(type="output_text", text='{"pass":true,"reason":"OK"}')
        message = dict(type="message", role="assistant", status="completed", content=[part])
        refusal = dict(type="refusal", refusal="no")
        result = dict(status="completed", output=[message])
        answers = [dict(result, output=items) for items in (
            [message, message], [message, dict(message, content=[refusal])],
            [dict(message, content=[part, refusal])], [dict(message, status="incomplete")],
            [dict(message, role="user")], [dict(type="function_call"), message])]
        answers.extend([dict(result, error={"message": "no"}),
                        dict(result, incomplete_details={"reason": "max_output_tokens"})])
        for text in ('{"pass":false,"pass":true,"reason":"OK"}', '{"pass":true,"reason":[]}',
                     '{"pass":true,"reason":"","reason":"OK"}', '{"pass":1,"reason":"OK"}'):
            answers.append(dict(result, output=[dict(message, content=[dict(part, text=text)])]))
        responses = [json.dumps(row) for row in answers]
        responses.append('{"status":"failed",' + json.dumps(result)[1:])
        for raw in responses:
            with self.subTest(raw=raw), patch.dict(f.os.environ, {"OPENAI_API_KEY": "test"}), \
                    patch.object(f.urllib.request, "urlopen", return_value=BytesIO(raw.encode())) as request:
                with self.assertRaises((f.Stop, ValueError)):
                    f.review(dict(reviewer="example"), self.snap, "diff", "behavior")
                request.assert_called_once()

    def test_builder_schema_checked_locally(self):
        file = dict(path=f.SAMPLE, content=f.FIX)
        for row in (file, dict(file, path="other/src/file.py"), dict(file, extra=1), dict(file, content=1)):
            part = dict(type="output_text", text=json.dumps(dict(files=[row])))
            msg = dict(type="message", role="assistant", status="completed", content=[part])
            raw = json.dumps(dict(status="completed", output=[msg])).encode()
            with self.subTest(row=row), patch.dict(f.os.environ, {"OPENAI_API_KEY": "test"}), \
                    patch.object(f.urllib.request, "urlopen", return_value=BytesIO(raw)):
                if row == file:
                    self.assertEqual(f.build(dict(self.cfg, builder="example"), self.snap), self.changes)
                else:
                    with self.assertRaisesRegex(f.Stop, "Invalid model output"):
                        f.build(dict(self.cfg, builder="example"), self.snap)

    def test_ambiguous_operator_and_github_data_rejected(self):
        raw = b'{"review":[{"PRIVATE":false,"PRIVATE":true}]}'
        self.out.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "^duplicate JSON field$"):
            f.read(self.out)
        with patch.object(f.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, raw)):
            with self.assertRaisesRegex(ValueError, "^duplicate JSON field$"):
                self._original_api("owner/project", "/pulls")

    def test_github_transport(self):
        with patch.object(f.subprocess, "run", return_value=f.subprocess.CompletedProcess(
                [], 0, stdout=b'{"sha":"ok"}')) as call:
            api = Harness._original_api
            self.assertEqual(api("owner/project", "/git/trees", {"a": 1})["sha"], "ok")
            self.assertEqual(json.loads(call.call_args.kwargs["input"]), {"a": 1})
            self.assertIn("POST", call.call_args.args[0])

    _original_api = staticmethod(f.api)

    def test_incomplete_usage_is_recorded_without_content(self):
        fake = MagicMock()
        result = dict(model="test-123", status="incomplete", usage={
            "input_tokens": 123, "input_tokens_details": {"cached_tokens": 30}, "output_tokens": 15})
        fake.__enter__.return_value.read.return_value = json.dumps(result)
        sink = BytesIO()
        token = f.USAGE.set(sink)
        try:
            with patch.dict(f.os.environ, {"OPENAI_API_KEY":"hidden"}), patch.object(
                    f.urllib.request, "urlopen", return_value=fake), self.assertRaises(f.Stop):
                f.model("test", "private text", {}, {})
        finally:
            f.USAGE.reset(token)
        self.assertEqual(json.loads(sink.getvalue()), dict(model="test", resolved_model="test-123",
                        input_tokens=123, output_tokens=15, cached_tokens=30, status="incomplete"))

    def test_unexpected_usage_fields_do_not_copy_payloads_into_costs(self):
        result = dict(model=["PRIVATE"], status="PRIVATE", usage={
            "input_tokens": True, "input_tokens_details": "PRIVATE", "output_tokens": {"PRIVATE": 10}})
        sink = BytesIO()
        token = f.USAGE.set(sink)
        try:
            with patch.dict(f.os.environ, {"OPENAI_API_KEY": "test"}), patch.object(
                    f.urllib.request, "urlopen", return_value=BytesIO(json.dumps(result).encode())):
                with self.assertRaises(f.Stop):
                    f.model("example", "test", {}, {})
        finally:
            f.USAGE.reset(token)
        self.assertEqual(json.loads(sink.getvalue()), dict(model="example", resolved_model=None,
                         status="failed", input_tokens=None, cached_tokens=None, output_tokens=None))
