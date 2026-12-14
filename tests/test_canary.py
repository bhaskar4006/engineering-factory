"""Synthetic observations only, using the real offline pipeline reducer."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import canary as c
from tools import pipeline

RECEIPT = set(("schema kind synthetic repo target key release deployment_id deployed_at snapshot_at "
               "assessed_at window_end expires_at policy_sha256 verdict signals").split())


class ServiceWindow(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.now = datetime.now(UTC).replace(microsecond=0)
        self.policy = c.read(c.EXAMPLES / "policy.json")
        self.policy["source"] = "offline"
        self.obs = c.read(c.EXAMPLES / "observations.json")
        d = self.policy["deployment"]
        self.deploy = self.now - timedelta(seconds=181)
        at = lambda offset: c.utc(self.deploy + timedelta(seconds=offset))
        base = dict(repo=d["repo"], sha=d["release"], push_id="push-1")
        events = [dict(base, kind="push", time=at(-60), branch="main", subject="Private subject"),
                  dict(base, kind="deploy", name=d["target"], attempt=d["deployment_id"],
                       time=at(0), state="success")]
        feed = self.tmp / "feed"
        feed.write_text("".join(json.dumps(row) + "\n" for row in events))
        self.state = pipeline.observe(pipeline.blank(d["repo"], d["target"], "offline"),
                                      None, feed=feed, at=at(180))
        self.item = self.state["changes"][0]
        self.row = self.item["evidence"]["deployments"][0]
        d.update(key=self.item["key"], deployed_at=self.row["time"])
        self.obs.update(deployment=d.copy(), policy_sha256=c.digest(self.policy),
                        start=at(30), end=at(150), exported_at=at(165))
        self.obs["journey"]["at"] = at(100)
        self.arm = self.obs["canary"]
        self.arm["p99_ms"] = 300

    def result(self, now=None):
        return c.assess(self.state, self.policy, self.obs, now=now or self.now)[0]

    def expect(self, verdict, *signals):
        result = self.result()
        self.assertEqual(result["verdict"], verdict, result["signals"])
        self.assertTrue(set(signals) <= set(result["signals"]), result["signals"])
        self.assertEqual(result["signals"], sorted(set(result["signals"])))

    def command(self, args, code):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            status = c.main(list(map(str, args)))
        self.assertEqual(status, code, output.getvalue())
        return output.getvalue()

    def cli(self, code, *extras, omit=False):
        args = ["check"]
        for flag, payload in (("state", self.state), ("policy", self.policy), ("observations", self.obs)):
            if omit and flag == "observations":
                continue
            path = self.tmp / (flag + ".json")
            path.write_text(json.dumps(payload))
            args.extend(["--" + flag, path])
        return self.command(args + list(extras), code)

    def test_traceable_demo(self):
        result, lines = c.demo()
        self.assertEqual(set(result), RECEIPT)
        self.assertTrue(result["synthetic"])
        self.assertEqual(result["verdict"], "CONCERN")
        self.assertEqual(result["signals"], ["p99"])
        self.assertEqual(result["release"], "ab8926ef"*5)
        self.assertEqual(result["deployment_id"], 33)
        self.assertEqual(result["expires_at"], "2026-12-10T15:50:30Z")
        self.assertIn("change 170", " ".join(lines))
        self.assertIn("allowed increase 80", " ".join(lines))
        path = self.tmp / "demo.json"
        self.assertIn("SIMULATION", self.command(["demo", "--receipt", path], 0))
        self.assertEqual(json.loads(path.read_text()), result)

    def test_no_simulated_live_claim(self):
        with self.assertRaises(c.Invalid):
            c.assess(pipeline.demo(), c.read(c.EXAMPLES / "policy.json"))

    def test_unverified_distinct_from_missing_and_healthy(self):
        result, _ = c.assess(self.state, self.policy, now=self.now)
        self.assertEqual(result["verdict"], "DEPLOYED_UNVERIFIED")
        self.assertEqual(result["signals"], [])
        self.assertIsNone(result["expires_at"])
        self.assertIsNone(result["window_end"])
        self.expect("WITHIN_POLICY")
        self.obs.pop("journey")
        self.expect("INSUFFICIENT_EVIDENCE", "journey")

    def test_cli_exits_and_minimal_receipt(self):
        out = self.tmp / "receipt.json"
        self.assertIn("DEPLOYED_UNVERIFIED", self.cli(3, omit=True))
        self.assertFalse(out.exists())
        with patch("subprocess.run", side_effect=AssertionError("No external actions")):
            text = self.cli(0, "--receipt", out)
        self.assertIn("WITHIN_POLICY", text)
        self.assertNotIn("Private subject", text)
        self.assertFalse(out.stat().st_mode & 0o077)
        saved = out.read_text()
        data = json.loads(saved)
        self.assertEqual(set(data), RECEIPT)
        self.assertFalse(data["synthetic"])
        for private in ("receipt-total", "checkout-http", "Private subject", "requests", "p95_ms", "errors"):
            self.assertNotIn(private, saved)
        self.arm["p99_ms"] = 500
        self.assertIn("CONCERN", self.cli(1))
        self.cli(2, "--receipt", out)
        self.assertEqual(saved, out.read_text())
        self.arm["complete"] = False
        self.assertIn("INSUFFICIENT_EVIDENCE", self.cli(3))

    def test_mismatched_identity_never_writes(self):
        out = self.tmp / "forbidden.json"
        for key, value in (("key", "c"*40 + "-" + "b"*12), ("release", "a"*40),
                           ("deployment_id", 4), ("deployment_id", True), ("repo", "wrong/repo"),
                           ("target", "staging"), ("deployed_at", self.obs["start"])):
            with self.subTest(key=key):
                old = self.obs["deployment"][key]
                self.obs["deployment"][key] = value
                self.cli(2, "--receipt", out)
                self.obs["deployment"][key] = old
                self.policy["deployment"][key] = value
                self.cli(2, "--receipt", out)
                self.policy["deployment"][key] = old
                self.assertFalse(out.exists())

    def test_no_history_or_stale_title_substitution(self):
        self.item["history"][-1]["status"] = "Deployed"
        for obj, field, val in ((self.item, "status", "Failed"), (self.row, "state", "inactive"),
                                (self.row, "state", "waiting"), (self.row, "task", "restart"),
                                (self.row, "transient", True), (self.row, "id", True),
                                (self.item, "checked", self.obs["end"]), (self.item, "errors", ["gap"]),
                                (self.item["evidence"], "errors", ["gap"]), (self.state, "errors", ["gap"])):
            with self.subTest(field=field), patch.dict(obj, {field: val}), self.assertRaises(c.Invalid):
                self.result()

    def test_unique_current_target_required(self):
        for collection, row in ((self.state["changes"], self.item),
                                (self.item["evidence"]["deployments"], self.row)):
            collection.append(deepcopy(row))
            with self.assertRaises(c.Invalid):
                self.result()
            collection.pop()
        self.item["source"] = deepcopy(self.item["evidence"])
        self.item["evidence"]["deployments"] = []
        with self.assertRaises(c.Invalid):
            self.result()

    def test_competing_release_makes_attribution_ambiguous(self):
        competing = deepcopy(self.item)
        competing.update(key="e"*40+"-"+"c"*12, sha="e"*40, release="e"*40)
        row = competing["evidence"]["deployments"][0]
        self.state["changes"].append(competing)
        for when in (self.row["time"], self.obs["start"]):
            row["time"] = when
            with self.assertRaises(c.Invalid):
                self.result()
        row.update(time=self.row["time"], state="waiting")
        with self.assertRaises(c.Invalid):
            self.result()
        row.update(time=c.utc(self.deploy - timedelta(seconds=30)), id=55, state="success")
        self.expect("WITHIN_POLICY")  # Offline attempt numbers are local to a push.
        self.state["mode"] = self.policy["source"] = "github"
        row.pop("origin")
        self.row.pop("origin")
        with self.assertRaises(c.Invalid):
            self.result()

    def test_pr_uses_merge_revision_not_head(self):
        state = pipeline.demo()
        item = next(i for i in state["changes"] if i.get("number") == 218)
        state.update(mode="github", changes=[item])
        policy = c.read(c.EXAMPLES / "policy.json") | {"source": "github"}
        obs = c.read(c.EXAMPLES / "observations.json") | {"policy_sha256": c.digest(policy)}
        now = c.instant(state["updated"])
        self.assertEqual(c.assess(state, policy, obs, now=now)[0]["verdict"], "CONCERN")
        for field, value in (("merged", False), ("head", "d"*40), ("merge_sha", item["sha"])):
            with patch.dict(item["pr"], {field: value}), self.assertRaises(c.Invalid):
                c.assess(state, policy, obs, now=now)

    def test_frozen_policy_and_measurement(self):
        self.policy["ceilings"]["p99_ms"] += 10
        self.expect("INSUFFICIENT_EVIDENCE", "attribution")
        self.obs.update(policy_sha256=c.digest(self.policy), measurement="different")
        self.expect("INSUFFICIENT_EVIDENCE", "attribution")

    def test_frozen_limits_and_distinct_control(self):
        for key, bad in (("warmup_seconds", -1), ("window_seconds", 0), ("max_age_seconds", 0),
                         ("max_age_seconds", 86401), ("min_requests", True), ("min_requests", 99),
                         ("canary_basis_points", 10000), ("split_tolerance_basis_points", 1000),
                         ("control_release", self.item["release"]), ("control_release", "0"*40)):
            with self.subTest(key=key), patch.dict(self.policy, {key: bad}), self.assertRaises(c.Invalid):
                self.result()
        for age in (1, 86400):
            c.validate(self.policy | {"max_age_seconds": age})

    def test_stale_and_future(self):
        expires = c.instant(self.obs["end"]) + timedelta(seconds=self.policy["max_age_seconds"])
        self.assertEqual(self.result(expires - timedelta(microseconds=1))["verdict"], "WITHIN_POLICY")
        stale = self.result(expires)
        self.assertEqual(stale["verdict"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(stale["signals"], ["freshness"])
        self.assertEqual(stale["expires_at"], c.utc(expires))
        with self.assertRaises(c.Invalid):
            self.result(self.now - timedelta(minutes=3))

    def test_interval_must_be_complete_and_confirmed(self):
        for key, when in (("start", self.row["time"]), ("end", self.obs["exported_at"]),
                          ("exported_at", self.obs["start"]), ("start", None),
                          ("exported_at", c.utc(self.now + timedelta(seconds=1)))):
            with patch.dict(self.obs, {key: when}):
                self.expect("INSUFFICIENT_EVIDENCE", "window")
                self.assertIsNone(self.result()["window_end"])
        self.state["updated"] = self.item["checked"] = self.obs["start"]
        self.expect("INSUFFICIENT_EVIDENCE", "window")

    def test_journey_is_independent_and_in_window(self):
        journey = self.obs["journey"]
        for key, wrong in (("at", self.obs["end"]), ("outcome", "unknown"), ("name", "other"),
                           ("release", self.policy["control_release"])):
            with patch.dict(journey, {key: wrong}):
                self.expect("INSUFFICIENT_EVIDENCE", "journey")
        journey.update(at=self.obs["start"], outcome="failed")
        self.obs.pop("control")
        self.expect("CONCERN", "journey", "coverage")

    def test_low_volume_and_missing_values_never_pass(self):
        for key, value in (("requests", False), ("requests", 9999), ("requests", 0),
                           ("complete", 1), ("errors", -1), ("errors", True), ("errors", 10001),
                           ("p95_ms", True), ("p99_ms", -1), ("p99_ms", 100),
                           ("p99_ms", float("inf")), ("p99_ms", None)):
            with self.subTest(key=key), patch.dict(self.arm, {key: value}):
                self.expect("INSUFFICIENT_EVIDENCE", "coverage")
        self.obs["control"]["release"] = self.item["release"]
        self.expect("INSUFFICIENT_EVIDENCE", "attribution")

    def test_mix_and_measured_split(self):
        self.obs["comparable"] = False
        self.expect("INSUFFICIENT_EVIDENCE", "traffic")
        self.obs["comparable"] = True
        self.obs["control"].update(requests=89000, errors=89)
        self.arm.update(requests=11000, errors=11)
        self.expect("WITHIN_POLICY")
        self.arm["requests"] += 1
        self.expect("INSUFFICIENT_EVIDENCE", "traffic")

    def test_exact_limits_and_zero_baseline_errors(self):
        self.obs["control"]["errors"] = 0
        self.arm.update(errors=5, p95_ms=160, p99_ms=340)
        self.expect("WITHIN_POLICY")
        for field, val, code in (("errors", 6, "error_rate"), ("p95_ms", 161, "p95"),
                                 ("p99_ms", Decimal("340.000001"), "p99")):
            with patch.dict(self.arm, {field: val}):
                self.expect("CONCERN", code)

    def test_shared_degradation_and_partial_coverage(self):
        self.obs["control"]["p99_ms"] = self.arm["p99_ms"] = 400
        self.arm.pop("p95_ms")
        self.expect("CONCERN", "control", "p99", "coverage")
        self.obs["control"]["p99_ms"] = 260
        self.obs["comparable"] = False
        self.expect("CONCERN", "p99", "traffic")

    def test_malformed_private_json_and_links(self):
        bad = self.tmp / "bad.json"
        link = self.tmp / "alias.json"
        link.symlink_to(bad)
        for text in ('{"PRIVATE":NaN}', '{"PRIVATE":3,"PRIVATE":4}', '{"PRIVATE":', 'null'):
            bad.write_text(text)
            for src in (bad, link):
                error = self.command(["check", "--policy", src, "--state", src], 2)
                self.assertNotIn("PRIVATE", error)


if __name__ == "__main__":
    unittest.main()
