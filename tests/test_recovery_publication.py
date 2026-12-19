import unittest
from recovery_publication import publish, READBACK_DELAYS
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
            publish("day", {}, lambda _: None, lambda *_: None, sleep=lambda _: None)

    def test_failed_write(self):
        def create(*args):
            raise TimeoutError("not committed")
        with self.assertRaises(TimeoutError):
            publish("day", {}, lambda _: None, create, sleep=lambda _: None)

    def test_read_failure(self):
        def read(key):
            raise PermissionError("forbidden")
        with self.assertRaises(PermissionError):
            publish("day", {}, read, lambda *_: self.fail("unexpected write"))


    def test_acknowledged_create_visible_after_two_absent_reads(self):
        sleeps, writes = [], []
        reads = iter([None, None, None, {"x": 1}])
        publish("day", {"x": 1}, lambda _: next(reads),
                lambda *args: writes.append(args), sleep=sleeps.append)
        self.assertEqual(writes, [("day", {"x": 1})])
        self.assertEqual(sleeps, list(READBACK_DELAYS))

    def test_lost_ack_visible_later(self):
        sleeps, writes = [], []
        reads = iter([None, None, {"x": 1}])
        def create(*args):
            writes.append(args)
            raise TimeoutError("lost ack")
        publish("day", {"x": 1}, lambda _: next(reads), create,
                sleep=sleeps.append)
        self.assertEqual(len(writes), 1)
        self.assertEqual(sleeps, [READBACK_DELAYS[0]])

    def test_visible_conflict_is_never_retried(self):
        sleeps = []
        reads = iter([None, None, {"x": 2}, {"x": 1}])
        with self.assertRaises(Conflict):
            publish("day", {"x": 1}, lambda _: next(reads), lambda *_: None,
                    sleep=sleeps.append)
        self.assertEqual(sleeps, [READBACK_DELAYS[0]])

    def test_post_create_transport_error_fails_closed(self):
        calls, sleeps = [], []
        def read(_):
            calls.append(1)
            if len(calls) == 1:
                return None
            raise PermissionError("denied")
        with self.assertRaises(PermissionError):
            publish("day", {}, read, lambda *_: None, sleep=sleeps.append)
        self.assertEqual(len(calls), 2)
        self.assertEqual(sleeps, [])

    def test_absence_exhausts_only_two_read_retries(self):
        reads, writes, sleeps = [], [], []
        def read(key):
            reads.append(key)
            return None
        with self.assertRaisesRegex(RuntimeError, "Remote publication not confirmed"):
            publish("day", {}, read, lambda *args: writes.append(args),
                    sleep=sleeps.append)
        self.assertEqual(reads, ["day"] * 4)
        self.assertEqual(len(writes), 1)
        self.assertEqual(sleeps, list(READBACK_DELAYS))
