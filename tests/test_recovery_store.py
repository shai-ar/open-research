import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from recovery_store import RecoveryStore, Conflict

class RecoveryStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "recovery.db"
        self.store = RecoveryStore(self.path)

    def test_restart_and_duplicate(self):
        self.assertTrue(self.store.enqueue("day", {"report": "a"}))
        reopened = RecoveryStore(self.path)
        self.assertEqual(reopened.get("report", "day"), {"report": "a"})
        self.assertFalse(reopened.enqueue("day", {"report": "a"}))
        with self.assertRaises(Conflict):
            reopened.enqueue("day", {"report": "b"})

    def test_concurrent_duplicate(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.store.enqueue("day", {"x": 1}), range(12)))
        self.assertEqual(sum(results), 1)

    def test_receipt_identity(self):
        with self.assertRaises(ValueError):
            self.store.receipt("a", {"slot": "b"})
        self.assertTrue(self.store.receipt("a", {"slot": "a"}))

    def test_rollback(self):
        db = self.store.connect()
        try:
            db.execute("INSERT INTO records VALUES (?,?,?)", ("report", "day", "{}"))
        finally:
            db.close()
        self.assertIsNone(RecoveryStore(self.path).get("report", "day"))
