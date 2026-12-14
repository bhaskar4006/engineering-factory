"""Offline Claude Code transport contract tests. The only CLI on PATH is a fake."""
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import claude_cli as cli
from tools import cost
import factory

NAME = "claude-code:sonnet"
RESOLVED = "claude-sonnet-4-6"
ANSWER = {"pass": True, "reason": "The fallback preserves spaces."}
SOURCE = "sample/src/visitor.py"


def obj(**props):
    return dict(type="object", properties=props, required=list(props), additionalProperties=False)


REVIEW = obj(**{"pass": {"type": "boolean"}, "reason": {"type": "string"}})
BUILD = obj(files={"type": "array", "items": obj(path={"type": "string", "enum": [SOURCE]},
                                                  content={"type": "string"})})


def completed(output=ANSWER):
    return dict(type="result", subtype="success", is_error=False, num_turns=2,
                total_cost_usd=0.1, session_id="do-not-log", modelUsage={RESOLVED: {}},
                usage=dict(input_tokens=10, cache_creation_input_tokens=0,
                           cache_read_input_tokens=5, output_tokens=4),
                structured_output=output)


class ClaudeCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.executable = self.root / "claude"
        env = {"PATH": str(self.root), "ANTHROPIC_API_KEY": "test-only",
               "GH_TOKEN": "private", "GITHUB_TOKEN": "private", "OPENAI_API_KEY": "private",
               "CLAUDE_CODE_OAUTH_TOKEN": "private", "ANTHROPIC_AUTH_TOKEN": "private",
               "ANTHROPIC_BASE_URL": "private", "HTTPS_PROXY": "private", "HOME": str(self.root)}
        clean = patch.dict(os.environ, env, clear=True)
        clean.start()
        self.addCleanup(clean.stop)
        self.log = BytesIO()

    def fake(self, code):
        self.executable.write_text(f"#!{sys.executable} -I\n" + code, encoding="utf8")
        self.executable.chmod(0o700)

    def reply(self, response, code=0):
        self.fake("import sys\nprint(" + repr(json.dumps(response)) +
                  f")\nprint('DO-NOT-LEAK', file=sys.stderr)\nsys.exit({code})\n")

    def call(self, schema=REVIEW, name=NAME):
        return cli.propose(name, "private-test-instruction",
                           {"issue": "private-test-data", "allowed": [SOURCE]}, schema, self.log)

    def test_bare_tool_free_process_and_minimal_usage(self):
        capture = self.root / "invocation.json"
        self.fake(f"""import json, os, pathlib, sys
cwd = pathlib.Path.cwd()
record = dict(args=sys.argv[1:], data=json.load(sys.stdin), cwd=str(cwd),
              empty=not any(cwd.iterdir()), private=(cwd.stat().st_mode & 0o077) == 0,
              has_test_key=os.getenv('ANTHROPIC_API_KEY') == 'test-only', env=list(os.environ),
              home=os.environ['HOME'])
pathlib.Path({str(capture)!r}).write_text(json.dumps(record))
print({json.dumps(completed())!r})
""")
        self.assertEqual(self.call(), ANSWER)
        invocation = json.loads(capture.read_text())
        args = invocation["args"]
        for flag in ("--bare", "--restricted", "-p", "--no-chrome", "--disable-slash-commands",
                     "--no-session-persistence", "--strict-mcp-config"):
            self.assertIn(flag, args)
        for key, value in [("--tools", ""), ("--permission-mode", "dontAsk"),
                           ("--permission-prompts", "none"), ("--disallowedTools", "mcp__*"),
                           ("--max-turns", "3"), ("--max-budget-usd", "2.00"),
                           ("--model", "sonnet"), ("--output-format", "json")]:
            self.assertEqual(args[args.index(key) + 1], value)
        self.assertTrue(invocation["empty"] and invocation["private"] and invocation["has_test_key"])
        self.assertFalse(Path(invocation["cwd"]).exists())
        self.assertFalse(Path(invocation["home"]).exists())
        self.assertEqual(invocation["data"]["instructions"], "private-test-instruction")
        self.assertEqual(invocation["data"]["payload"]["issue"], "private-test-data")
        for secret in ("private-test", "test-only", SOURCE):
            self.assertNotIn(secret, str(args))
        for key in ("GH_TOKEN", "GITHUB_TOKEN", "OPENAI_API_KEY", "ANTHROPIC_AUTH_TOKEN",
                    "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_BASE_URL", "HTTPS_PROXY"):
            self.assertNotIn(key, invocation["env"])
        self.assertEqual(json.loads(self.log.getvalue()), dict(
            model=NAME, resolved_model=RESOLVED, status="completed",
            input_tokens=15, cached_tokens=5, output_tokens=4))

    def test_scope_in_stdin_only_and_enum_enforced(self):
        output = {"files": [{"path": SOURCE, "content": "return value\n"}]}
        self.fake(f"""import json, sys
assert {SOURCE!r} not in str(sys.argv)
assert json.load(sys.stdin)['payload']['allowed'] == [{SOURCE!r}]
print({json.dumps(completed(output))!r})
""")
        self.assertEqual(self.call(BUILD), output)
        for invalid in ({"files": [{"path": "elsewhere", "content": "x"}]},
                        {"files": "wrong"}, {"files": [{"path": SOURCE, "content": 1}]},
                        {"files": [{"path": SOURCE, "content": "x", "extra": True}]}):
            self.reply(completed(invalid))
            with self.assertRaises(ValueError):
                self.call(BUILD)

    def test_no_silent_success_or_log_leakage(self):
        for delta in ({"subtype": "error_max_turns"}, {"is_error": True}, {"type": "tool"},
                      {"structured_output": None}, {"num_turns": 4}, {"total_cost_usd": 2.01},
                      {"permission_denials": [{"tool": "DO-NOT-LEAK"}]},
                      {"structured_output": {"pass": 1, "reason": "DO-NOT-LEAK"}},
                      {"structured_output": {"pass": True, "reason": "DO-NOT-LEAK", "extra": 1}}):
            self.reply(completed() | delta | {"result": "DO-NOT-LEAK"})
            with self.assertRaises(ValueError) as caught:
                self.call()
            self.assertNotIn("DO-NOT-LEAK", str(caught.exception))
        self.reply(completed(), code=1)
        with self.assertRaises(ValueError):
            self.call()
        self.assertNotIn(b"DO-NOT-LEAK", self.log.getvalue())
        self.assertTrue(all(json.loads(row)["status"] == "failed"
                            for row in self.log.getvalue().splitlines()))

    def test_non_json_and_duplicate_fields_fail_closed(self):
        self.fake("print('private-test-error')")
        with self.assertRaises(ValueError) as caught:
            self.call()
        self.assertNotIn("private-test-error", str(caught.exception))
        self.assertEqual(cli.parse(b'{"k":"v","k":2}'), {})
        self.assertEqual(cli.parse(b'["untrusted"]'), {})
        self.assertEqual(cli.parse(b'\xff'), {})
        self.assertEqual(cli.parse(b'{"key":1}' + b' ' * 1024**2), {})

    def test_cache_writes_and_mixed_models_are_unpriced(self):
        created = completed()
        created["usage"]["cache_creation_input_tokens"] = 7
        mixed = completed() | {"modelUsage": {RESOLVED: {}, "claude-haiku-4-5": {}}}
        for response in (created, mixed, completed() | {"usage": {}}):
            self.reply(response)
            self.assertEqual(self.call(), ANSWER)
        rows = [json.loads(line) for line in self.log.getvalue().splitlines()]
        self.assertEqual(rows[0]["input_tokens"], 22)
        self.assertIsNone(rows[1]["resolved_model"])
        self.assertTrue(all(row["cached_tokens"] is None for row in rows))
        (self.root / "usage.jsonl").write_bytes(self.log.getvalue())
        (self.root / "evidence.json").write_text('{"mode":"live"}')
        rates = {key: dict(input=5, cached_input=1, output=10) for key in (RESOLVED, NAME)}
        report = cost.reconcile(self.root, rates)
        self.assertEqual(report["coverage"], "partial")
        self.assertEqual(report["totals"]["priced_responses"], 0)

    def test_explicit_key_and_trusted_path_required(self):
        with self.assertRaisesRegex(ValueError, "executable"):
            self.call()
        self.reply(completed())
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "ANTHROPIC_API_KEY"):
                self.call()
        with patch.dict(os.environ, {"PATH": "."}):
            with self.assertRaisesRegex(ValueError, "executable"):
                self.call()
        self.assertFalse(self.log.getvalue())

    def test_reject_invalid_model_and_unsupported_schema(self):
        self.reply(completed())
        for bad in ("sonnet", "claude-code:", "claude-code:--help", "claude-code:sonnet;other"):
            with self.assertRaises(ValueError):
                self.call(name=bad)
        for malformed in ({"type": "string"}, REVIEW | {"additionalProperties": True},
                          obj(example={"type": "number"}), obj(example={"type": "string", "maxLength": 5})):
            with self.assertRaises(ValueError):
                self.call(malformed)
        self.assertFalse(self.log.getvalue())
        self.assertEqual(cli.propose("claude-code:" + RESOLVED, "check", {}, REVIEW, None), ANSWER)

    def test_factory_routes_builder_and_reviewer_without_fallback(self):
        cfg = dict(builder=NAME, reviewer=NAME, editable=[SOURCE], probe="withheld")
        snap = dict(body="approved issue", files={SOURCE: "before\n"})
        token = factory.USAGE.set(self.log)
        self.addCleanup(factory.USAGE.reset, token)
        with patch.object(factory.urllib.request, "urlopen") as openai:
            self.reply(completed({"files": [{"path": SOURCE, "content": "after\n"}]}))
            self.assertEqual(factory.build(cfg, snap), {SOURCE: "after\n"})
            self.reply(completed())
            self.assertEqual(factory.review(cfg, snap, "approved diff", "review"), ANSWER)
            self.reply(completed(), code=1)
            with self.assertRaises(ValueError):
                factory.build(cfg, snap)
            with self.assertRaises(factory.Stop):
                factory.model("claude-unprefixed", "task", {}, {})
            openai.assert_not_called()
        self.assertEqual([json.loads(line)["status"] for line in self.log.getvalue().splitlines()],
                         ["completed", "completed", "failed"])

    def test_unverifiable_budget_stops(self):
        for key in ("num_turns", "total_cost_usd"):
            result = completed()
            del result[key]
            self.reply(result)
            with self.assertRaises(ValueError):
                self.call()

    def test_timeout_is_sanitized_and_reported(self):
        self.reply(completed())
        with patch("tools.claude_cli.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("private-cmd", 180, output=b"private-content")) as run:
            with self.assertRaisesRegex(ValueError, "timed out") as caught:
                self.call()
        self.assertFalse(run.call_args.kwargs["shell"])
        self.assertEqual(run.call_args.kwargs["timeout"], 180)
        self.assertNotIn("private", str(caught.exception))
        row = json.loads(self.log.getvalue())
        self.assertEqual(row["status"], "failed")
        self.assertIsNone(row["input_tokens"])


if __name__ == "__main__":
    unittest.main()
