import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from recovery_store import RecoveryStore
from research_completion import complete

class Backend:
    def __init__(self):
        self.records = {}
        self.fail = True
    def read(self, key):
        return self.records.get(key)
    def create(self, key, payload):
        if key.startswith("receipt-") and self.fail:
            raise TimeoutError("receipt write interrupted")
        self.records[key] = payload

class CompletionTests(unittest.TestCase):
    def setUp(self):
        patcher = patch('recovery_publication.time.sleep')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_resume_after_interrupted_receipt(self):
        backend = Backend()
        state = {"date": "2026-12-14", "repos": {}, "complete": True}
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(TimeoutError):
                complete(state, "slot", "a"*40, RecoveryStore(Path(root)/"first.db"), backend)
            self.assertEqual(len(backend.records), 1)
            backend.fail = False
            receipt = complete(state, "slot", "a"*40, RecoveryStore(Path(root)/"fresh.db"), backend)
            self.assertEqual(receipt["commit"], "a"*40)
            self.assertEqual(len(backend.records), 2)

    def test_incomplete_rejected(self):
        with self.assertRaises(ValueError):
            complete({"complete": False}, "slot", "a"*40, None, None)


    def test_ci_reference_survives_fresh_attempt(self):
        from recovery_watchdog import record_key
        backend = Backend()
        state = {"date": "2026-12-14", "repos": {}, "complete": True}
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(TimeoutError):
                complete(state, "slot", "a"*40, RecoveryStore(Path(root)/"first.db"),
                         backend, run_info={"run_id": 5, "run_attempt": 1})
            self.assertEqual(len(backend.records), 2)
            backend.fail = False
            complete(state, "slot", "a"*40, RecoveryStore(Path(root)/"second.db"),
                     backend, run_info={"run_id": 6, "run_attempt": 2})
            self.assertEqual(backend.read(record_key("ci", "slot")),
                             {"slot": "slot", "commit": "a"*40, "run_id": 5, "run_attempt": 1})
            self.assertEqual(len(backend.records), 3)
