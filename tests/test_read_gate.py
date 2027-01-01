import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
class ReadGateTest(unittest.TestCase):
    def test_goal_has_read_gate(self):
        t=(ROOT/"skills-src/factory-goal/SKILL.md").read_text()
        self.assertIn("Read gate before edits", t)
        self.assertIn("AGENTS.md", t)
        self.assertIn("non-negotiables inline", t)
    def test_map_has_read_gate(self):
        t=(ROOT/"skills-src/factory-map/SKILL.md").read_text()
        self.assertIn("Read gate", t)
        self.assertIn("non-negotiables", t)
if __name__=="__main__": unittest.main()
