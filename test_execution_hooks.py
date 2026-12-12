import unittest
from datetime import datetime, timezone, timedelta
from execution_hooks import assess, stale_slots

class EvidenceTests(unittest.TestCase):
    def test_missing(self):
        self.assertEqual(assess(None, "slot", None, lambda _: True, lambda _: True), "missing")

    def test_unverified(self):
        receipt = {"slot": "slot", "commit": "a"*40}
        self.assertEqual(assess(receipt, "slot", None, lambda _: False, lambda _: True), "unverified")
        self.assertEqual(assess(receipt, "slot", None, lambda _: True, lambda _: False), "committed")
        self.assertEqual(assess(receipt, "slot", None, lambda _: True, lambda s: s == "a"*40), "ci_verified")

    def test_stale(self):
        now = datetime(2026, 12, 12, 6, tzinfo=timezone.utc)
        old = now - timedelta(hours=3)
        recent = now - timedelta(hours=1)
        self.assertEqual(stale_slots([old, recent], {}, now), [old.isoformat()])
        self.assertEqual(stale_slots([old], {old.isoformat(): {}}, now), [old.isoformat()])
        self.assertEqual(stale_slots([old], {old.isoformat(): {"slot": old.isoformat()}}, now), [])

    def test_deferred_not_success(self):
        self.assertEqual(assess({"slot":"slot","status":"deferred"}, "slot", None, lambda _: True, lambda _: True), "deferred")
