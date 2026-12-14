"""Regression for delayed scheduled discovery across Amsterdam midnight."""
import unittest
from datetime import datetime, timezone
from research_slots import latest_slot

class DelayedDiscoveryTests(unittest.TestCase):
    def test_original_day(self):
        created = datetime(2026,12,14,20,12,tzinfo=timezone.utc)
        started = datetime(2026,12,15,0,30,tzinfo=timezone.utc)
        slot = latest_slot(created)
        self.assertEqual(slot.date().isoformat(), "2026-12-14")
        self.assertNotEqual(slot.date(), started.date())
