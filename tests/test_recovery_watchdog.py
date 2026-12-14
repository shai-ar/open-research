import unittest
from datetime import datetime, timezone, timedelta
from recovery_watchdog import reconcile, record_key

class Backend:
    def __init__(self):
        self.records = {}
    def read(self, key):
        return self.records.get(key)
    def create(self, key, payload):
        if key in self.records:
            raise RuntimeError("exists")
        self.records[key] = payload

class WatchdogTests(unittest.TestCase):
    def test_overdue_replay(self):
        now = datetime.now(timezone.utc)
        slot = now - timedelta(hours=3)
        backend = Backend()
        calls = []
        dispatch = lambda slot, key: calls.append(key)
        for _ in range(2):
            self.assertEqual(reconcile([slot], now, backend, lambda _: False, lambda _: False, dispatch), [slot.isoformat()])
        self.assertEqual(len(calls), 1)

    def test_verified_receipt(self):
        now = datetime.now(timezone.utc)
        slot = now - timedelta(hours=3)
        backend = Backend()
        backend.create(record_key("receipt", slot.isoformat()), {"slot": slot.isoformat(), "commit": "a"*40})
        self.assertEqual(reconcile([slot], now, backend, lambda _: True, lambda _: True, lambda *_: self.fail("unexpected dispatch")), [])

    def test_conflicting_dispatch_fails_before_side_effect(self):
        now = datetime.now(timezone.utc)
        slot = now - timedelta(hours=3)
        backend = Backend()
        backend.create(record_key("dispatch", slot.isoformat()), {"status": "invalid"})
        with self.assertRaisesRegex(RuntimeError, "Conflicting dispatch"):
            reconcile([slot], now, backend, lambda _: False, lambda _: False,
                      lambda *_: self.fail("unexpected dispatch"))
