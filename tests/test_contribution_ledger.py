from datetime import datetime, timezone
import unittest

from tools.contribution_ledger import summarize, timestamp


def entry(scope="repair", pr=1, sha="a"*40, when="2026-12-19T17:00:00Z", **overrides):
    return dict({"scope": scope, "repo": "shai-ar/open-research", "pr": pr,
                 "verified_sha": sha, "ci_runs": [123], "outcome": "real test",
                 "status": "draft", "delivered_at": when,
                 "verified_at": when}, **overrides)


class ContributionLedgerTests(unittest.TestCase):
    now = datetime(2026, 12, 19, 22, 30, tzinfo=timezone.utc)

    def test_exact_rolling_window_excludes_cutoff_and_future(self):
        records = [entry("old", 1, "a"*40, "2026-12-18T22:30:00Z"),
                   entry("new", 2, "b"*40, "2026-12-18T23:30:01+01:00"),
                   entry("future", 3, "c"*40, "2026-12-19T22:30:01Z")]
        report = summarize(records, self.now)
        self.assertEqual(report["scope_ids"], ["new"])
        self.assertEqual(report["shortfall"], 62)

    def test_deduplicate_revisions_and_commit_pr_identity(self):
        a = entry()
        b = entry(sha="b"*40, when="2026-12-19T18:00:00Z", status="merged")
        report = summarize([a, a, b], self.now)
        self.assertEqual(report["verified_scopes"], 1)
        self.assertEqual(report["merged"], 1)
        for other in (entry("duplicate", 1, "b"*40), entry("duplicate", 2, "a"*40)):
            with self.assertRaisesRegex(ValueError, "multiple scopes"):
                summarize([a, other], self.now)

    def test_latest_verified_revision_updates_status_without_refreshing_delivery(self):
        original = entry()
        revised = entry(
            sha="b"*40,
            verified_at="2026-12-19T18:00:00Z",
            status="merged",
            outcome="same scope merged after exact-head checks",
        )
        report = summarize([original, revised], self.now)
        self.assertEqual(report["verified_scopes"], 1)
        self.assertEqual(report["merged"], 1)
        self.assertEqual(report["draft_or_review_ready"], 0)

    def test_later_retry_does_not_refresh_first_delivery(self):
        first = entry(
            when="2026-12-18T21:59:00Z",
            verified_at="2026-12-18T22:00:00Z",
        )
        retry = entry(
            sha="b"*40,
            when="2026-12-18T23:00:00Z",
            verified_at="2026-12-19T22:01:00Z",
            status="merged",
        )
        self.assertEqual(summarize([first, retry], self.now)["verified_scopes"], 0)

    def test_wait_for_verification(self):
        late = entry(verified_at="2026-12-19T22:30:01Z")
        self.assertEqual(summarize([late], self.now)["verified_scopes"], 0)

    def test_routine_reverification_does_not_refresh_stale_delivery(self):
        stale = entry(when="2026-12-18T21:59:00Z", verified_at="2026-12-19T22:00:00Z")
        self.assertEqual(summarize([stale], self.now)["verified_scopes"], 0)

    def test_validation(self):
        for bad in (entry(ci_runs=[]), entry(ci_runs=[False]), entry(sha="invalid"),
                    entry(status="pending"), entry(repo="other/repo"),
                    entry(delivered_at="2026-12-19T17:00:00")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                summarize([bad], self.now)
        with self.assertRaises(ValueError):
            timestamp("2026-12-19T12:00:00")

    def test_conflicting_revision_same_timestamp_rejected(self):
        with self.assertRaisesRegex(ValueError, "conflicting evidence verification timestamp"):
            summarize([entry(), entry(sha="b"*40)], self.now)
