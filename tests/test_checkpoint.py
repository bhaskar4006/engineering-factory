"""Checkpoint hooks: remind, re-inject, verify — deterministically.

Covers tools/checkpoint.py init/status/emit/steer/nudge/stamp/hook,
staleness, caps, redaction, fail-open, no-.factory silence, and the
Stop-nudge loop guard. Live compaction behavior is an eval protocol
(examples/checkpoint-hooks/README.md), not CI.
"""

import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "checkpoint", ROOT / "tools" / "checkpoint.py"
)
checkpoint = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checkpoint)

NOW = 1_800_000_000.0


def make_project(tmp: str, checkpoint_text: str = "Goal: ship\nNext: F4\n") -> Path:
    project = Path(tmp)
    factory = project / ".factory"
    factory.mkdir()
    (factory / "features.json").write_text(
        json.dumps(
            {
                "goal": "Greeter",
                "features": [
                    {"id": "F1", "description": "a", "check": "c", "passes": True},
                    {"id": "F4", "description": "b", "check": "c", "passes": False},
                ],
            }
        ),
        encoding="utf-8",
    )
    (factory / "progress.md").write_text("# Progress\n", encoding="utf-8")
    (factory / "checkpoint.md").write_text(checkpoint_text, encoding="utf-8")
    return project


def stamp(project: Path, at: float = NOW) -> None:
    with redirect_stdout(io.StringIO()):
        checkpoint.cmd_stamp(project, project / ".factory", at)


class InitStatusTest(unittest.TestCase):
    def test_init_creates_templates_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            factory = project / ".factory"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(checkpoint.cmd_init(project, factory), 0)
            for name in ("features.json", "progress.md", "checkpoint.md", ".gitignore"):
                self.assertTrue((factory / name).exists(), name)
            (factory / "checkpoint.md").write_text("mine\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                checkpoint.cmd_init(project, factory)
            self.assertEqual(
                (factory / "checkpoint.md").read_text(encoding="utf-8"), "mine\n"
            )

    def test_status_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            factory = project / ".factory"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(checkpoint.cmd_status(project, factory, NOW), 1)
            stamp(project)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(checkpoint.cmd_status(project, factory, NOW), 0)

    def test_no_factory_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    checkpoint.main(["--project", tmp, "status"]), 2
                )

    def test_dir_escape_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(
                checkpoint.resolve_factory_dir(Path(tmp), "../outside")
            )


class StalenessTest(unittest.TestCase):
    def test_unstamped_is_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            stale, reason = checkpoint.staleness(project, project / ".factory", NOW)
            self.assertTrue(stale)
            self.assertIn("no stamp", reason)

    def test_edited_checkpoint_is_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            stamp(project)
            (project / ".factory" / "checkpoint.md").write_text(
                "Goal: changed\n", encoding="utf-8"
            )
            stale, reason = checkpoint.staleness(project, project / ".factory", NOW)
            self.assertTrue(stale)
            self.assertIn("changed since", reason)

    def test_old_checkpoint_is_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            stamp(project, at=NOW - checkpoint.STALE_AGE_SECONDS - 1)
            stale, _ = checkpoint.staleness(project, project / ".factory", NOW)
            self.assertTrue(stale)

    def test_commit_after_stamp_is_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            env = {
                "GIT_AUTHOR_NAME": "t",
                "GIT_AUTHOR_EMAIL": "t@example.com",
                "GIT_COMMITTER_NAME": "t",
                "GIT_COMMITTER_EMAIL": "t@example.com",
                "PATH": "/usr/bin:/bin",
            }
            subprocess.run(["git", "-C", tmp, "init", "-q"], check=True, env=env)
            subprocess.run(["git", "-C", tmp, "add", "-A"], check=True, env=env)
            subprocess.run(
                ["git", "-C", tmp, "commit", "-qm", "one"], check=True, env=env
            )
            stamp(project, at=time.time())
            (project / "code.py").write_text("x = 1\n", encoding="utf-8")
            subprocess.run(["git", "-C", tmp, "add", "-A"], check=True, env=env)
            subprocess.run(
                ["git", "-C", tmp, "commit", "-qm", "two"], check=True, env=env
            )
            stale, reason = checkpoint.staleness(
                project, project / ".factory", time.time()
            )
            self.assertTrue(stale, reason)


class EmitSteerTest(unittest.TestCase):
    def test_emit_bounded_and_bannered_when_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp, "Goal: x\n" + "y" * 9000)
            text = checkpoint.emit_text(
                project, project / ".factory", NOW, 2800
            )
            self.assertLessEqual(len(text), 2800)
            self.assertIn("CHECKPOINT STALE", text)
            self.assertIn("elided", text)

    def test_emit_redacts_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(
                tmp, "Goal: x\napi_key=sk-1234567890abcdefghij\nNext: F4\n"
            )
            stamp(project)
            text = checkpoint.emit_text(project, project / ".factory", NOW, 2800)
            self.assertNotIn("sk-1234567890abcdefghij", text)
            self.assertIn("[REDACTED]", text)

    def test_emit_json_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            stamp(project)
            out = io.StringIO()
            with redirect_stdout(out):
                checkpoint.main(
                    ["--project", tmp, "emit", "--format", "claude"]
                )
            payload = json.loads(out.getvalue())
            context = payload["hookSpecificOutput"]["additionalContext"]
            self.assertIn("1/2 passing", context)
            self.assertIn("next: F4", context)

    def test_steer_bounded_with_verbatim_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp, "Goal: ship it\nNext: F4 in src/greeter.py\n")
            text = checkpoint.steer_text(project / ".factory")
            self.assertLessEqual(len(text), checkpoint.STEER_MAX_CHARS)
            self.assertIn("Next: F4 in src/greeter.py", text)


class NudgeGuardTest(unittest.TestCase):
    def test_nudge_once_per_episode(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)  # unstamped = stale
            factory = project / ".factory"
            first = checkpoint.nudge_decision(project, factory, NOW)
            self.assertIsNotNone(first)
            second = checkpoint.nudge_decision(project, factory, NOW + 60)
            self.assertIsNone(second)
            later = checkpoint.nudge_decision(
                project, factory, NOW + checkpoint.NUDGE_MIN_INTERVAL_SECONDS + 1
            )
            self.assertIsNone(later)  # same state never nudges twice

    def test_fresh_never_nudges(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            stamp(project)
            self.assertIsNone(
                checkpoint.nudge_decision(project, project / ".factory", NOW)
            )


class HookDispatchTest(unittest.TestCase):
    def hook(self, client, event, project, payload=None):
        factory = project / ".factory"
        return checkpoint.hook_output(
            client, event, project, factory, NOW, payload or {}
        )

    def test_session_start_shapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            stamp(project)
            claude = json.loads(self.hook("claude", "SessionStart", project))
            self.assertIn(
                "additionalContext", claude["hookSpecificOutput"]
            )
            kiro = self.hook("kiro", "SessionStart", project)
            self.assertIn("checkpoint", kiro.lower())

    def test_clear_is_silent(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            stamp(project)
            self.assertEqual(
                self.hook("claude", "SessionStart", project, {"source": "clear"}),
                "",
            )

    def test_codex_precompact_warns_only_when_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)
            warning = json.loads(self.hook("codex", "PreCompact", project))
            self.assertIn("systemMessage", warning)
            stamp(project)
            self.assertEqual(self.hook("codex", "PreCompact", project), "")

    def test_codex_stop_off_and_stop_hook_active_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)  # stale
            self.assertEqual(self.hook("codex", "Stop", project), "")
            self.assertEqual(
                self.hook(
                    "claude", "Stop", project, {"stop_hook_active": True}
                ),
                "",
            )

    def test_claude_stop_nudge_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = make_project(tmp)  # stale
            payload = json.loads(self.hook("claude", "Stop", project))
            context = payload["hookSpecificOutput"]["additionalContext"]
            self.assertIn("stale", context)
            self.assertNotIn("decision", json.dumps(payload))

    def test_hook_mode_silent_without_factory_and_fail_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "checkpoint.py"),
                    "--project",
                    tmp,
                    "hook",
                    "--client",
                    "claude",
                    "--event",
                    "SessionStart",
                ],
                input="not json{",
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")


class InstallTest(unittest.TestCase):
    def test_install_preview_apply_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(
                    checkpoint.cmd_install(project, "codex", apply=False), 0
                )
            self.assertIn("preview", out.getvalue())
            self.assertFalse((project / ".codex" / "hooks.json").exists())
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    checkpoint.cmd_install(project, "codex", apply=True), 0
                )
            config = json.loads(
                (project / ".codex" / "hooks.json").read_text(encoding="utf-8")
            )
            self.assertIn("SessionStart", config["hooks"])
            self.assertNotIn("Stop", config["hooks"])  # off in v1
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    checkpoint.cmd_install(project, "codex", apply=True), 0
                )

    def test_install_refuses_clobber(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            target = project / ".kiro" / "hooks" / "factory-checkpoint.json"
            target.parent.mkdir(parents=True)
            target.write_text('{"version": "v1", "hooks": []}', encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    checkpoint.cmd_install(project, "kiro", apply=True), 1
                )


if __name__ == "__main__":
    unittest.main()
