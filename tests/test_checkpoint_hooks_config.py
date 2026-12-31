"""Plugin hook wiring sanity: allowlisted events, real script, no blocks.

Pins hooks/hooks.json and the example templates so a config edit
cannot silently add a blocking Stop hook or point at a missing file.
"""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_EVENTS = {"SessionStart", "PreCompact", "PostCompact", "Stop"}


class PluginHooksConfigTest(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(
            (ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8")
        )

    def test_events_allowlisted_and_script_exists(self):
        self.assertTrue((ROOT / "tools" / "checkpoint.py").exists())
        for event, entries in self.config["hooks"].items():
            self.assertIn(event, ALLOWED_EVENTS)
            for entry in entries:
                for hook in entry["hooks"]:
                    self.assertEqual(hook["type"], "command")
                    self.assertIn("checkpoint.py", " ".join(hook["args"]))
                    self.assertIn("timeout", hook)

    def test_session_start_skips_clear(self):
        matcher = self.config["hooks"]["SessionStart"][0]["matcher"]
        self.assertNotIn("clear", matcher)
        self.assertIn("compact", matcher)

    def test_no_blocking_decision_anywhere(self):
        self.assertNotIn("decision", json.dumps(self.config))

    def test_plugin_version_bumped_for_hooks(self):
        plugin = json.loads(
            (ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
        )
        self.assertEqual(plugin["version"], "0.2.1")


class ExampleTemplatesTest(unittest.TestCase):
    def test_codex_template_has_no_stop(self):
        config = json.loads(
            (ROOT / "examples" / "checkpoint-hooks" / "codex-hooks.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertNotIn("Stop", config["hooks"])

    def test_kiro_template_events(self):
        config = json.loads(
            (ROOT / "examples" / "checkpoint-hooks" / "kiro-hooks.json").read_text(
                encoding="utf-8"
            )
        )
        triggers = {hook["trigger"] for hook in config["hooks"]}
        self.assertEqual(
            triggers, {"SessionStart", "PreCompact", "PostCompact", "Stop"}
        )

    def test_sample_checkpoint_within_budget(self):
        text = (
            ROOT / "examples" / "checkpoint-hooks" / ".factory" / "checkpoint.md"
        ).read_text(encoding="utf-8")
        self.assertLessEqual(len(text), 4000)
        self.assertIn("Next:", text)


if __name__ == "__main__":
    unittest.main()
