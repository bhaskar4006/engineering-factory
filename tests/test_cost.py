"""Offline reconciliation tests. Model IDs, responses and prices are synthetic."""
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from tools import cost
import factory


PRICE = Path(__file__).resolve().parents[1] / "examples/prices.json"
ROW = dict(model="example-model", resolved_model="example-model-01", input_tokens=1000,
           cached_tokens=400, output_tokens=200, status="completed")


def put(target, data):
    target.write_text(json.dumps(data), encoding="utf8")


def write_rows(folder, *rows, name="usage.jsonl"):
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_text("".join((row if isinstance(row, str) else json.dumps(row)) + "\n"
                            for row in rows), encoding="utf8")
    return path


class Reconciliation(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.rates = cost.prices(PRICE)

    def report(self):
        return cost.reconcile(self.root, self.rates)

    def test_run_and_direct_log_apply_cached_discount_once(self):
        path = write_rows(self.root, ROW, ROW, ROW)
        put(self.root / "evidence.json", {"mode": "live"})
        result = self.report()
        self.assertEqual(result, cost.reconcile(path, self.rates))
        self.assertEqual(result["coverage"], "reconciled")
        self.assertEqual(result["models"]["example-model-01"], result["totals"])
        totals = result["totals"]
        self.assertEqual(totals["known_input_tokens"], 3000)
        self.assertEqual(totals["known_uncached_tokens"], 1800)
        self.assertEqual(totals["known_cached_tokens"], 1200)
        self.assertEqual(totals["known_output_tokens"], 600)
        self.assertEqual(totals["rate_keys"], ["example-model"])
        self.assertEqual(totals["fallback_responses"], 3)
        self.assertEqual(Decimal(totals["usd_subtotal"]), Decimal("0.009"))

    def test_factory_records_usage_before_rejecting_incomplete_response(self):
        fake = MagicMock()
        fake.__enter__.return_value.read.return_value = json.dumps(dict(
            model="example-model-01", status="incomplete",
            usage=dict(input_tokens=1000, input_tokens_details=dict(cached_tokens=400),
                       output_tokens=200),
        )).encode()
        path = self.root / "usage.jsonl"
        with path.open("xb") as stream, patch.dict(factory.os.environ, {"OPENAI_API_KEY": "dummy"}), \
                patch.object(factory.urllib.request, "urlopen", return_value=fake):
            token = factory.USAGE.set(stream)
            try:
                with self.assertRaises(factory.Stop):
                    factory.model("example-model", "private-instructions", {"text": "private-data"}, {})
            finally:
                factory.USAGE.reset(token)
        logged = json.loads(path.read_text())
        self.assertEqual(logged, ROW | {"status": "incomplete"})
        result = self.report()
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(Decimal(result["totals"]["usd_subtotal"]), Decimal("0.003"))

    def test_resolved_id_wins_and_decimal_math_is_exact(self):
        self.rates["example-model-01"] = dict(input=Decimal("0.000000000001"), cached_input=0, output=0)
        tiny = ROW | {"input_tokens": 401}
        write_rows(self.root, tiny, tiny, tiny)
        put(self.root / "evidence.json", {"mode": "live"})
        totals = self.report()["totals"]
        self.assertEqual(totals["rate_keys"], ["example-model-01"])
        self.assertEqual(totals["fallback_responses"], 0)
        self.assertEqual(totals["usd_subtotal"], "0.000000000000000003")

    def test_batch_includes_failed_responses_and_does_not_imply_final_bill(self):
        put(self.root / "summary.json", {"mode": "live", "tasks": [
            {"id": name, "status": status} for name, status in (
                ("first", "passed"), ("second", "failed"), ("third", "skipped"),
                ("fourth", "failed"), ("fifth", "running"))]})
        write_rows(self.root / "first", ROW, ROW, ROW)
        write_rows(self.root / "second", ROW | {"status": "incomplete", "resolved_model": "other"})
        result = self.report()
        self.assertEqual(result["job_states"], dict(passed=1, failed=2, skipped=1, running=1))
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["totals"]["noncompleted"], 1)
        self.assertEqual(Decimal(result["totals"]["usd_subtotal"]), Decimal("0.012"))
        self.assertEqual(len(result["models"]), 2)
        self.assertTrue(any("fourth" in warning for warning in result["warnings"]))

    def test_unpriced_and_partial_rows_keep_known_counts(self):
        put(self.root / "evidence.json", {"mode": "live"})
        write_rows(self.root, ROW, ROW | {"cached_tokens": None},
                   ROW | {"model": "unknown", "resolved_model": None})
        result = self.report()
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["totals"]["incomplete_usage"], 1)
        self.assertEqual(result["totals"]["known_input_tokens"], 3000)
        self.assertEqual(result["totals"]["priced_responses"], 1)
        self.assertIsNone(result["models"]["unknown"]["usd_subtotal"])
        self.assertEqual(Decimal(result["totals"]["usd_subtotal"]), Decimal("0.003"))

    def test_bad_rows_do_not_hide_following_valid_responses_or_leak_text(self):
        write_rows(self.root, "secret", '{"model":"a","model":"b"}', ROW | {"input_tokens": False},
                   ROW | {"cached_tokens": 1100}, ROW | {"output_tokens": -1}, ROW)
        result = self.report()
        self.assertEqual(result["invalid_rows"], 5)
        self.assertEqual(result["totals"]["priced_responses"], 1)
        self.assertNotIn("secret", json.dumps(result))
        self.assertEqual(result["coverage"], "partial")

    def test_null_counters_and_model_are_never_priced_as_free(self):
        write_rows(self.root, {key: None for key in ROW})
        result = self.report()
        self.assertIn("(unknown)", result["models"])
        self.assertEqual(result["totals"]["noncompleted"], 1)
        self.assertEqual(result["totals"]["incomplete_usage"], 1)
        self.assertIsNone(result["totals"]["usd_subtotal"])

    def test_direct_research_log_uses_exact_companion(self):
        log = write_rows(self.root, ROW, name="experiment.usage.jsonl")
        write_rows(self.root, ROW, ROW, name="other.usage.jsonl")
        self.assertEqual(cost.reconcile(log)["coverage"], "partial")
        put(self.root / "experiment.json", dict(experiment="independent-check-assignment-v1", model_calls=1))
        result = cost.reconcile(log)
        self.assertEqual(result["totals"]["responses"], 1)
        self.assertEqual(result["coverage"], "reconciled")
        self.assertIsNone(result["totals"]["usd_subtotal"])

    def test_confirmed_demos_expect_no_responses(self):
        put(self.root / "summary.json", dict(mode="demo", tasks=[dict(id="demo", status="passed")]))
        self.assertEqual(self.report()["coverage"], "reconciled")
        write_rows(self.root / "demo", ROW)
        self.assertEqual(self.report()["coverage"], "partial")

    def test_missing_or_unlisted_logs(self):
        put(self.root / "summary.json", dict(mode="live", tasks=[dict(id="first", status="passed")]))
        result = self.report()
        self.assertEqual(result["coverage"], "partial")
        self.assertIsNone(result["totals"]["usd_subtotal"])
        write_rows(self.root / "first", ROW, ROW, ROW)
        write_rows(self.root / "not-listed", ROW)
        result = self.report()
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["totals"]["responses"], 4)

    def test_unsafe_or_duplicate_jobs(self):
        for names in [["../outside"], ["one", "one"]]:
            put(self.root / "summary.json", dict(mode="live", tasks=[
                dict(id=name, status="passed") for name in names]))
            with self.assertRaises(ValueError):
                self.report()

    def test_no_symlink_log(self):
        (self.root / "usage.jsonl").symlink_to(PRICE)
        with self.assertRaises(ValueError):
            self.report()

    def test_bad_prices_stop_report(self):
        path = self.root / "rates.json"
        for rate in [-1, True, "1.2", None, 1e-13, float("nan"), float("inf")]:
            put(path, {"usd_per_million_tokens": {"a": {"input": rate, "output": 1, "cached_input": 2}}})
            with self.assertRaises(ValueError):
                cost.prices(path)
        path.write_text('{"usd_per_million_tokens": {}, "usd_per_million_tokens": {}}')
        with self.assertRaises(ValueError):
            cost.prices(path)

    def test_cli_returns_distinct_exit_codes(self):
        args = [str(self.root), "--prices", str(PRICE)]
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(cost.main([*args, "--json"]), 1)
        self.assertEqual(json.loads(output.getvalue())["coverage"], "partial")
        put(self.root / "evidence.json", dict(mode="local"))
        with redirect_stdout(StringIO()) as text:
            self.assertEqual(cost.main(args), 0)
        self.assertIn("provider billing", text.getvalue())
        with redirect_stderr(StringIO()):
            self.assertEqual(cost.main([str(self.root / "missing")]), 2)


if __name__ == "__main__":
    unittest.main()
