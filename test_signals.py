"""Evidence reader tests without network access."""

from copy import deepcopy
import json
import subprocess
import unittest
from unittest.mock import patch

import signals

REPO = "https://github.com/example/service"
PR = REPO + "/pull/123"
ISSUE = REPO + "/issues/8"
WHEN = "2026-04-12T15:09:08Z"
OID = "b" * 40


def pull(state="OPEN", draft=False, checks="SUCCESS", review="APPROVED"):
    rollup = None if checks is None else {"state": checks}
    commit = {"oid": OID, "statusCheckRollup": rollup}
    return dict(
        url=PR, state=state, isDraft=draft, updatedAt=WHEN,
        headRefOid=OID, reviewDecision=review, commits={"nodes": [{"commit": commit}]},
    )


def issue(url=ISSUE, state="CLOSED", reason="COMPLETED"):
    return dict(url=url, state=state, stateReason=reason, updatedAt=WHEN)


def result(*items, **extra):
    data = {f"q{i}": {"item": item} for i, item in enumerate(items)}
    return subprocess.CompletedProcess([], 0, json.dumps({"data": data, **extra}))


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        mock = patch("signals.subprocess.run")
        self.run = mock.start()
        self.addCleanup(mock.stop)

    def test_query_variables_and_output_scope(self):
        self.run.return_value = result(pull(), issue())
        snapshot = signals.collect([PR, ISSUE, PR])
        self.assertEqual(snapshot, {
            PR: dict(state="OPEN", state_reason=None, updated="2026-04-12", checks="SUCCESS", review="APPROVED"),
            ISSUE: dict(state="CLOSED", state_reason="COMPLETED", updated="2026-04-12", checks="N/A", review="N/A"),
        })
        self.run.assert_called_once()
        command = self.run.call_args.args[0]
        self.assertEqual(command, ["gh", "api", "graphql", "--hostname", "github.com", "--input", "-"])
        body = json.loads(self.run.call_args.kwargs["input"])
        self.assertTrue(body["query"].startswith("query Signals"))
        self.assertEqual(body["query"].count("stateReason"), 1)
        self.assertEqual(body["variables"], dict(
            o0="example", r0="service", n0=123, o1="example", r1="service", n1=8))
        for word in ("mutation", "title", "login", "author", "body", "assignee", "example", "service"):
            self.assertNotIn(word, body["query"].lower())

    def test_offline_validator(self):
        self.assertTrue(signals.validate_url(PR))
        self.assertTrue(signals.validate_url(ISSUE))
        with self.assertRaises(ValueError):
            signals.validate_url(ISSUE + "/")
        self.run.assert_not_called()

    def test_no_calls_for_empty_or_invalid_selection(self):
        self.assertEqual(signals.collect([]), {})
        bad = [
            None, 7, {}, [], PR + "/", PR + " ", PR + "\n", PR + "/files", PR + "?x=1",
            PR + "#issuecomment", PR.replace("https://", "http://"),
            PR.replace("github.com", "github.com.evil.example"),
            PR.replace("github.com", "github.com@other.example"),
            PR.replace("github.com", "user@github.com"), PR.replace("github.com", "github.com:443"),
            PR.replace("example", ".."), PR.replace("service", "."), PR.replace("service", "%2e%2e"),
            PR.replace("example", "a/b"), PR.replace("pull", "pulls"), ISSUE.replace("issues", "issue"),
            REPO + "/pull/٠١", REPO + "/issues/0", REPO + "/pull/03", REPO + "/pull/2147483648",
        ]
        first_batch = [REPO + "/issues/" + str(i) for i in range(1, 26)]
        for value in bad:
            with self.subTest(value=value), self.assertRaises(ValueError):
                signals.collect(first_batch + [value])
        with self.assertRaises(ValueError):
            signals.collect(PR)
        self.run.assert_not_called()

    def test_state_signals_and_nullable_fields(self):
        for state, draft, expected in [
            ("OPEN", True, "DRAFT"), ("OPEN", False, "OPEN"),
            ("MERGED", False, "MERGED"), ("CLOSED", True, "CLOSED"),
        ]:
            with self.subTest(expected=expected):
                self.run.return_value = result(pull(state, draft, None, None))
                data = signals.collect([PR])[PR]
                self.assertEqual(data["state"], expected)
                self.assertIsNone(data["state_reason"])
                self.assertEqual(data["checks"], "UNAVAILABLE")
                self.assertEqual(data["review"], "UNAVAILABLE")

    def test_issue_reasons_preserved_including_explicit_null(self):
        for state, reason in [
            ("CLOSED", "COMPLETED"), ("CLOSED", "NOT_PLANNED"), ("CLOSED", "DUPLICATE"),
            ("CLOSED", None), ("OPEN", "REOPENED"), ("OPEN", None),
        ]:
            with self.subTest(state=state, reason=reason):
                self.run.return_value = result(issue(state=state, reason=reason))
                data = signals.collect([ISSUE])[ISSUE]
                self.assertEqual((data["state"], data["state_reason"]), (state, reason))
        partial = issue()
        del partial["stateReason"]
        for invalid in [partial, issue(reason="UNRECOGNIZED")]:
            with self.subTest(invalid=invalid), self.assertRaises(RuntimeError):
                self.run.return_value = result(invalid)
                signals.collect([ISSUE])

    def test_done_requires_completion_evidence(self):
        import portfolio

        for item, flagged in [
            (pull("CLOSED"), True), (issue(reason="NOT_PLANNED"), True),
            (issue(reason="DUPLICATE"), True), (issue(reason=None), True),
            (issue(state="OPEN", reason="REOPENED"), True),
            (pull("MERGED"), False), (issue(reason="COMPLETED"), False),
        ]:
            with self.subTest(item=item):
                plan = portfolio.read(portfolio.EXAMPLE)
                task = next(x for x in plan["work"] if x["status"] == "Done")
                task["evidence"] = item["url"]
                self.run.return_value = result(item)
                report = portfolio.prepare(plan, github=True)
                row = next(x for x in report["work"] if x["id"] == task["id"])
                self.assertEqual("Verify completion" in row["flags"], flagged)
                self.assertEqual(row["status"], "Done")

    def test_no_invented_green_status(self):
        for checks in ("FAILURE", "ERROR", "PENDING", "EXPECTED"):
            with self.subTest(checks=checks):
                self.run.return_value = result(pull(checks=checks, review="CHANGES_REQUESTED"))
                data = signals.collect([PR])[PR]
                self.assertEqual(data["checks"], checks)
                self.assertEqual(data["review"], "CHANGES_REQUESTED")

    def test_normalizes_timestamp_to_utc_and_retains_key(self):
        url = ISSUE.replace("example", "Example")
        self.run.return_value = result({**issue(), "updatedAt": "2026-04-12T01:00:00+03:00"})
        self.assertEqual(signals.collect([url])[url]["updated"], "2026-04-11")

    def test_invalid_or_stale_evidence_aborts_snapshot(self):
        bad = [
            None, {}, dict(url=PR), {**pull(), "reviewDecision": "OK"},
            {**pull(), "state": "unknown"}, {**pull(), "isDraft": None},
            {**pull(), "updatedAt": "2026-04-12"}, {**pull(), "url": ISSUE},
            {**pull(), "headRefOid": "c" * 40}, {**pull(), "commits": {"nodes": []}},
            pull(checks="green"), pull(checks=""), pull(review=""),
        ]
        for key in ("isDraft", "headRefOid", "reviewDecision", "url", "updatedAt", "commits"):
            item = pull()
            del item[key]
            bad.append(item)
        item = pull()
        del item["commits"]["nodes"][0]["commit"]["statusCheckRollup"]
        bad.append(item)
        for broken in bad:
            with self.subTest(broken=broken), self.assertRaises(RuntimeError):
                self.run.return_value = result(issue(), broken)
                signals.collect([ISSUE, PR])

    def test_failed_api_calls_do_not_expose_details_or_partial_results(self):
        private = "PRIVATE_CONTEXT"
        for response in [
            result(issue(), pull(), errors=[{"message": private}]),
            result(issue()),
            subprocess.CompletedProcess([], 1, private, private),
            subprocess.CompletedProcess([], 0, private),
            subprocess.CompletedProcess([], 0, "null"),
            subprocess.CompletedProcess([], 0, '{"data": null}'),
            FileNotFoundError(private), subprocess.TimeoutExpired(private, 60),
        ]:
            self.run.side_effect = [response]
            with self.subTest(response=response), self.assertRaises(RuntimeError) as caught:
                signals.collect([ISSUE, PR])
            self.assertNotIn(private, str(caught.exception))

    def test_batched_reads_keep_order_and_fail_closed_on_last_page(self):
        links = [REPO + "/issues/" + str(i) for i in range(1, 23)]
        first = result(*(issue(url) for url in links[:20]))
        last = result(*(issue(url) for url in links[20:]))
        self.run.side_effect = [first, last]
        self.assertEqual(list(signals.collect(links)), links)
        self.assertEqual(self.run.call_count, 2)
        self.run.side_effect = [deepcopy(first), result(None)]
        with self.assertRaisesRegex(RuntimeError, "unique link 21"):
            signals.collect(links)


if __name__ == "__main__":
    unittest.main()
