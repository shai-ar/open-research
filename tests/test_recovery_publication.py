import unittest
from recovery_publication import publish
from recovery_store import Conflict

class PublicationTests(unittest.TestCase):
    def test_duplicate(self):
        records = {}
        calls = []
        def create(key, value):
            calls.append(key)
            records[key] = value
        publish("day", {"x": 1}, records.get, create)
        publish("day", {"x": 1}, records.get, create)
        self.assertEqual(calls, ["day"])

    def test_lost_acknowledgement(self):
        records = {}
        def create(key, value):
            records[key] = value
            raise TimeoutError("response lost")
        publish("day", {"x": 1}, records.get, create)
        self.assertEqual(records["day"], {"x": 1})

    def test_competing_writer(self):
        records = {}
        def create(key, value):
            records[key] = {"x": 2}
            raise Conflict("already exists")
        with self.assertRaises(Conflict):
            publish("day", {"x": 1}, records.get, create)

    def test_missing_readback(self):
        with self.assertRaises(RuntimeError):
            publish("day", {}, lambda _: None, lambda *_: None)

    def test_failed_write(self):
        def create(*args):
            raise TimeoutError("not committed")
        with self.assertRaises(TimeoutError):
            publish("day", {}, lambda _: None, create)

    def test_read_failure(self):
        def read(key):
            raise PermissionError("forbidden")
        with self.assertRaises(PermissionError):
            publish("day", {}, read, lambda *_: self.fail("unexpected write"))
