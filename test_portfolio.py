from copy import deepcopy
from io import BytesIO
import json
import unittest
from unittest.mock import patch, MagicMock

import factory
import portfolio as p


class Portfolio(unittest.TestCase):
    def setUp(self):
        self.data = p.read(p.EXAMPLE)
        self.batch = {"schema": 1, "mode": "demo", "tasks": [
            {"id": "greet-blank", "status": "passed", "repo": "example/one", "issue": 7}]}

    def test_estimates(self):
        records = p.prepare(self.data, True)["programs"]
        self.assertEqual([r["health"] for r in records], ["Act", "Clear", "Act"])
        self.assertEqual([r["estimate"]["financial"] for r in records], [630, 300, -450])
        self.assertEqual(sum(x["estimate"]["hours"] for x in records), 78)
        self.assertEqual(sum(x["estimate"]["capacity"] for x in records), 6630)
        self.assertEqual(records[0]["progress"], .5)
        self.assertAlmostEqual(records[1]["progress"], 7 / 9)
        self.assertLess(records[2]["progress"], 0)

    def test_unpriced_distinct_from_zero(self):
        self.data["programs"][0]["value"] = None
        self.assertIsNone(p.prepare(self.data)["programs"][0]["estimate"])

    def test_unknown_inputs(self):
        for key, value in (("confidence", 1.1), ("cost", -3), ("rate", True), ("margin", float("nan"))):
            data = deepcopy(self.data)
            data["programs"][0]["value"][key] = value
            with self.assertRaises(ValueError):
                p.prepare(data)
        for key, value in (("team", "Other"), ("program", "Other"), ("id", "review"), ("id", "none"),
                           ("evidence", "https://other.example/test"), ("updated", "2040-01-01"),
                           ("depends", ["unknown"]), ("depends", ["greet-padding"])):
            data = deepcopy(self.data)
            data["work"][0][key] = value
            with self.assertRaises(ValueError):
                p.prepare(data)

    def test_flags(self):
        self.data["teams"]["Cedar"] = 1
        data = p.prepare(self.data)
        self.assertIn("Over limit", data["work"][0]["flags"])
        self.assertIn("Unaligned", data["work"][-1]["flags"])
        self.assertIn("Stale", data["work"][5]["flags"])
        self.assertIn("Evidence missing", data["work"][2]["flags"])

    def test_snapshot_cannot_close_a_task(self):
        data = p.prepare(self.data, True, [self.batch])
        self.assertEqual(data["work"][0]["build"], "passed")
        self.assertEqual(data["work"][0]["status"], "Review")

    def test_batch_binding(self):
        with self.assertRaises(ValueError):
            p.prepare(deepcopy(self.data), False, [self.batch])
        with self.assertRaises(ValueError):
            p.prepare(deepcopy(self.data), True, [self.batch, self.batch])
        self.batch["mode"] = "live"
        with self.assertRaises(ValueError):
            p.prepare(deepcopy(self.data), False, [self.batch])
        self.data["work"][0]["evidence"] = "https://github.com/example/one/issues/7"
        self.assertEqual(p.prepare(self.data, False, [self.batch])["work"][0]["build"], "passed")

    def test_xss(self):
        self.data["work"][0]["title"] = "</script><img src=x>"
        html = p.render(p.prepare(self.data))
        self.assertNotIn("</script><img", html)
        self.assertNotIn(".innerHTML", html)
        self.assertIn("default-src 'none'", html)

    def test_partial_or_red_evidence(self):
        url = "https://github.com/example/one/pull/7"
        self.data["work"][2]["evidence"] = url
        with patch("signals.collect", return_value={}):
            with self.assertRaises(ValueError):
                p.prepare(deepcopy(self.data), github=True)
        sig = {"state": "OPEN", "checks": "FAILURE", "review": "CHANGES_REQUESTED"}
        with patch("signals.collect", return_value={url: sig}):
            data = p.prepare(self.data, github=True)
            self.assertEqual(data["programs"][1]["health"], "Act")
            self.assertIn("Verify completion", data["work"][2]["flags"])

    def test_incomplete_usage_is_recorded_without_content(self):
        fake = MagicMock()
        result = dict(model="test-123", status="incomplete", usage={
            "input_tokens": 123, "input_tokens_details": {"cached_tokens": 30}, "output_tokens": 15})
        fake.__enter__.return_value.read.return_value = json.dumps(result)
        sink = BytesIO()
        token = factory.USAGE.set(sink)
        try:
            with patch.dict(factory.os.environ, {"OPENAI_API_KEY":"hidden"}), patch.object(
                    factory.urllib.request, "urlopen", return_value=fake), self.assertRaises(factory.Stop):
                factory.model("test", "private text", {}, {})
        finally:
            factory.USAGE.reset(token)
        self.assertEqual(json.loads(sink.getvalue()), dict(model="test", resolved_model="test-123",
                        input_tokens=123, output_tokens=15, cached_tokens=30, status="incomplete"))
