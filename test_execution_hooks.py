import unittest
from datetime import datetime, timezone, timedelta
from execution_hooks import assess, stale_slots

class EvidenceTests(unittest.TestCase):
    def test_missing(self):
        self.assertEqual(assess(None, "slot", None, lambda _: True, lambda _: True), "missing")

    def test_unverified(self):
        receipt = {"slot": "slot", "commit": "a"*40, "status": "committed"}
        self.assertEqual(assess(receipt, "slot", None, lambda _: False, lambda _: True), "unverified")
        self.assertEqual(assess(receipt, "slot", None, lambda _: True, lambda _: False), "committed")
        self.assertEqual(assess(receipt, "slot", None, lambda _: True, lambda s: s == "a"*40), "ci_verified")

    def test_stale(self):
        now = datetime(2026, 12, 12, 6, tzinfo=timezone.utc)
        old = now - timedelta(hours=3)
        recent = now - timedelta(hours=1)
        self.assertEqual(stale_slots([old, recent], {}, now), [old.isoformat()])
        self.assertEqual(stale_slots([old], {old.isoformat(): {}}, now), [old.isoformat()])
        self.assertEqual(stale_slots([old], {old.isoformat(): {"slot": old.isoformat()}}, now), [old.isoformat()])

    def test_deferred_not_success(self):
        self.assertEqual(assess({"slot":"slot","status":"deferred"}, "slot", None, lambda _: True, lambda _: True), "deferred")

    def test_overdue_requires_verified_evidence(self):
        now = datetime(2026, 12, 12, 6, tzinfo=timezone.utc)
        old = now - timedelta(hours=3)
        key = old.isoformat()
        receipt = {"slot": key, "commit": "a"*40, "status": "committed"}
        for commit_ok, ci_ok in [(False, False), (False, True), (True, False), (True, True)]:
            self.assertEqual(stale_slots([old], {key: receipt}, now,
                verify_commit=lambda _: commit_ok, verify_ci=lambda _: ci_ok),
                [] if commit_ok and ci_ok else [key])
        self.assertEqual(stale_slots([old], {key: dict(receipt, status="deferred")}, now,
            verify_commit=lambda _: True, verify_ci=lambda _: True), [key])


    def test_invalid_status_cannot_pass_evidence_gate(self):
        now = datetime(2026, 12, 12, 6, tzinfo=timezone.utc)
        slot = now - timedelta(hours=3)
        key = slot.isoformat()
        def unexpected(_):
            self.fail("Invalid status must not call evidence verifiers")
        for extra in ({}, {"status": None}, {"status": "failed"},
                      {"status": "requested"}, {"status": "unknown"}):
            receipt = {"slot": key, "commit": "a"*40, **extra}
            with self.subTest(extra=extra):
                self.assertEqual(assess(receipt, key, now, unexpected, unexpected), "unverified")
                self.assertEqual(stale_slots([slot], {key: receipt}, now,
                    verify_commit=unexpected, verify_ci=unexpected), [key])
