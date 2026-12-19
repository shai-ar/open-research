"""Fault injection for immutable publication; no network or credentials."""
import unittest
from recovery_publication import publish, Conflict

class PublicationTests(unittest.TestCase):
    def test_lost_ack(self):
        records = {}
        def create(k,p):
            records[k]=p
            raise TimeoutError('lost ack')
        publish('k', {'x':1}, records.get, create)
        publish('k', {'x':1}, records.get, lambda *a: self.fail('duplicate create'))
    def test_conflict(self):
        records = {}
        def create(k,p):
            records[k]={'x':2}
            raise TimeoutError()
        with self.assertRaises(Conflict):
            publish('k', {'x':1}, records.get, create)
    def test_no_commit(self):
        def create(k,p): raise TimeoutError()
        with self.assertRaises(TimeoutError):
            publish('k', {}, lambda k: None, create, sleep=lambda _: None)
    def test_unconfirmed(self):
        with self.assertRaises(RuntimeError):
            publish('k', {}, lambda k: None, lambda *a: None, sleep=lambda _: None)
    def test_read_denied(self):
        def read(k): raise PermissionError()
        with self.assertRaises(PermissionError):
            publish('k', {}, read, lambda *a: self.fail('unexpected write'))
