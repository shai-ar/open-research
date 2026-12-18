import unittest
from datetime import datetime, timezone
from research_slots import latest_slot

class SlotTests(unittest.TestCase):
    def test_delayed_winter(self):
        self.assertEqual(latest_slot(datetime(2026,12,14,16,45,tzinfo=timezone.utc)).isoformat(),
                         "2026-12-14T17:12:00+01:00")

    def test_summer(self):
        self.assertEqual(latest_slot(datetime(2026,7,14,15,45,tzinfo=timezone.utc)).isoformat(),
                         "2026-07-14T17:12:00+02:00")

    def test_naive_rejected(self):
        with self.assertRaises(ValueError):
            latest_slot(datetime(2026,12,14))
