"""Generated skill copies must match their canonical source.

Edit skills-src/<name>/SKILL.md or skills-src/clients/<client>.yaml, then run
python3 tools/generate_skills.py and commit both.
"""
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "generate_skills", ROOT / "tools/generate_skills.py")
generate_skills = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generate_skills)


class GeneratedSkillsTest(unittest.TestCase):
    def test_generated_copies_match_source(self):
        for rel, expected in sorted(generate_skills.render_all(ROOT).items()):
            path = ROOT / rel
            self.assertTrue(path.exists(), f"missing generated file: {rel}")
            self.assertEqual(
                path.read_text(), expected,
                f"{rel} drifted from skills-src/ source; "
                "run python3 tools/generate_skills.py")

    def test_no_root_skills_dir_for_plugin_discovery(self):
        # Claude Code always scans a root skills/ directory and the manifest
        # skills key adds to it; canonical source lives in skills-src/ so the
        # plugin registers each skill once (generated .claude/skills copies).
        self.assertFalse((ROOT / "skills").exists())
        plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
        for rel in plugin["skills"]:
            self.assertTrue((ROOT / rel).is_dir(), rel)


if __name__ == "__main__":
    unittest.main()
