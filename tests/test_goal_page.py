"""Check the offline goal composer without launching an assistant or browser."""
import base64
import hashlib
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def elements(self, name):
        return [attrs for tag, attrs in self.tags if tag == name]


class GoalPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "examples/sessions/index.html").read_text(encoding="utf8")
        cls.page = Page()
        cls.page.feed(cls.html)
        cls.page.close()
        cls.script, = re.findall(r"<script>(.*?)</script>", cls.html, re.S)

    def test_offline_page_pins_one_script_and_has_no_external_inputs(self):
        self.assertEqual(self.page.elements("script"), [{}])
        policy, = [item["content"] for item in self.page.elements("meta")
                   if item.get("http-equiv") == "Content-Security-Policy"]
        digest = base64.b64encode(hashlib.sha256(self.script.encode()).digest()).decode()
        for clause in ("default-src 'none'", "script-src 'sha256-" + digest + "'",
                       "form-action 'none'", "base-uri 'none'"):
            self.assertIn(clause, policy.split("; "))
        for _, attrs in self.page.tags:
            self.assertFalse({"href", "src", "action"} & attrs.keys())
        self.assertNotRegex(self.script, r"fetch\(|XMLHttpRequest|localStorage|sessionStorage|indexedDB|"
                                         r"\.innerHTML|\.outerHTML|\.readText\(|\.sendBeacon\(")

    def test_client_prefixes_match_the_installed_commands(self):
        clients = {item["value"] for item in self.page.elements("input") if item.get("name") == "assistant"}
        self.assertEqual(clients, {"codex", "claude", "kiro"})
        self.assertIn("client === 'codex' ? '$factory-goal' : '/factory-goal'", self.script)
        for client, folder in (("codex", ".agents"), ("claude", ".claude"), ("kiro", ".kiro")):
            prompt = ("$" if client == "codex" else "/") + "factory-goal GOAL"
            source = (ROOT / folder / "skills/factory-goal/SKILL.md").read_text(encoding="utf8")
            self.assertIn(prompt, source)
        self.assertIn("regular Kiro agent", self.script)

    def test_examples_are_editable_and_copy_has_a_manual_fallback(self):
        examples = [item["data-goal"] for item in self.page.elements("button") if "data-goal" in item]
        self.assertEqual(len(set(examples)), 4)
        self.assertEqual(examples[0], "Fix blank names to show Guest. Preserve saved names exactly. "
                                      "Add and run local tests.")
        self.assertIn("reports/release.json", examples[3])
        for text in examples:
            self.assertEqual(len(text.splitlines()), 1)
        fields = {item["id"]: item for item in self.page.elements("textarea")}
        self.assertNotIn("readonly", fields["goal"])
        self.assertIn("readonly", fields["preview"])
        self.assertEqual(set(fields), {item["for"] for item in self.page.elements("label") if "for" in item})
        self.assertIn("navigator.clipboard.writeText", self.script)
        self.assertIn("preview.select()", self.script)
        self.assertIn('role="status"', self.html)
        self.assertIn("works alone", self.html)
        self.assertIn("Closing a session", self.html)
