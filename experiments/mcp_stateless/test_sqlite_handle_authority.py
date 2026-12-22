"""SQLite handle authority: persistence, isolation and transaction controls."""
from __future__ import annotations

import math
import tempfile
import threading
import unittest
from pathlib import Path

from sqlite_handle_authority import HandleDenied, SQLiteHandleAuthority


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class SQLiteHandleAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "handles.sqlite3"
        self.clock = Clock()
        self.secret = b"k" * 32
        self.counter = iter(f"token-{i}" for i in range(1000))
        self.store = SQLiteHandleAuthority(
            self.path, secret=self.secret, clock=self.clock,
            token_factory=lambda: next(self.counter),
        )

    def second_worker(self):
        return SQLiteHandleAuthority(
            self.path, secret=self.secret, clock=self.clock,
            token_factory=lambda: next(self.counter),
        )

    def test_handle_survives_new_store_instance_and_revokes_across_instances(self):
        token = self.store.issue(principal="tenant-a:user-1", resource="workflow-7", ttl_seconds=30)
        other = self.second_worker()
        self.assertEqual(other.resolve(token=token, principal="tenant-a:user-1"), "workflow-7")
        other.revoke(token=token, principal="tenant-a:user-1")
        with self.assertRaises(HandleDenied):
            self.store.resolve(token=token, principal="tenant-a:user-1")

    def test_database_contains_digest_not_bearer_token(self):
        token = self.store.issue(principal="tenant-a:user-1", resource="workflow-7", ttl_seconds=30)
        import sqlite3
        with sqlite3.connect(self.path) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(handles)")}
            self.assertEqual(columns, {"digest", "principal", "resource", "expires_at"})
            stored = db.execute("SELECT digest FROM handles").fetchone()[0]
        self.assertNotEqual(stored, token.encode())

    def test_unicode_principal_can_resolve_and_revoke_handle(self):
        principal = "tenant-Å:user-雪"
        token = self.store.issue(
            principal=principal, resource="workflow-unicode", ttl_seconds=30
        )
        self.assertEqual(
            self.second_worker().resolve(token=token, principal=principal),
            "workflow-unicode",
        )
        with self.assertRaises(HandleDenied):
            self.second_worker().resolve(token=token, principal=principal + "-other")
        self.second_worker().revoke(token=token, principal=principal)
        with self.assertRaises(HandleDenied):
            self.store.resolve(token=token, principal=principal)

    def test_cross_principal_read_and_revoke_are_denied(self):
        token = self.store.issue(principal="tenant-a:user-1", resource="approval-2", ttl_seconds=30)
        other = self.second_worker()
        with self.assertRaises(HandleDenied):
            other.resolve(token=token, principal="tenant-b:user-1")
        with self.assertRaises(HandleDenied):
            other.revoke(token=token, principal="tenant-b:user-1")
        self.assertEqual(self.store.resolve(token=token, principal="tenant-a:user-1"), "approval-2")

    def test_expiry_is_enforced_by_a_different_instance(self):
        token = self.store.issue(principal="p", resource="r", ttl_seconds=5)
        self.clock.now += 5
        with self.assertRaises(HandleDenied):
            self.second_worker().resolve(token=token, principal="p")

    def test_invalid_and_overflowing_lifetimes_fail_before_insert(self):
        for ttl in (0, -1, math.nan, math.inf, -math.inf, True, 10**10000):
            with self.subTest(ttl_type=type(ttl).__name__), self.assertRaises(ValueError):
                self.store.issue(principal="p", resource="r", ttl_seconds=ttl)
        with self.assertRaises(ValueError):
            SQLiteHandleAuthority(self.path, secret=self.secret, clock=lambda: math.inf).issue(
                principal="p", resource="r", ttl_seconds=1
            )

    def test_invalid_runtime_clock_fails_closed_without_consuming_handle(self):
        invalid_values = (math.nan, math.inf, -math.inf, True, "100", 10**10000)
        tokens = iter(f"runtime-clock-{index}" for index in range(len(invalid_values)))
        for invalid_now in invalid_values:
            with self.subTest(invalid_now_type=type(invalid_now).__name__):
                clock = Clock()
                store = SQLiteHandleAuthority(
                    self.path, secret=self.secret, clock=clock,
                    token_factory=lambda: next(tokens),
                )
                token = store.issue(
                    principal="tenant-a:user-1", resource="workflow-99", ttl_seconds=30
                )
                clock.now = invalid_now
                with self.assertRaises(ValueError):
                    store.resolve(token=token, principal="tenant-a:user-1")
                with self.assertRaises(ValueError):
                    store.revoke(token=token, principal="tenant-a:user-1")
                clock.now = 101.0
                self.assertEqual(
                    store.resolve(token=token, principal="tenant-a:user-1"),
                    "workflow-99",
                )

    def test_ttl_below_clock_resolution_is_rejected_before_insert(self):
        self.clock.now = 1e16
        with self.assertRaisesRegex(ValueError, "below clock resolution"):
            self.store.issue(principal="p", resource="r", ttl_seconds=1.0)
        import sqlite3
        with sqlite3.connect(self.path) as db:
            count = db.execute("SELECT COUNT(*) FROM handles").fetchone()[0]
        self.assertEqual(count, 0)

    def test_token_factory_must_return_non_empty_string(self):
        bad = SQLiteHandleAuthority(
            self.path, secret=self.secret, clock=self.clock, token_factory=lambda: None
        )
        with self.assertRaises(ValueError):
            bad.issue(principal="p", resource="r", ttl_seconds=1)

    def test_concurrent_instances_issue_distinct_handles(self):
        stores = [self.second_worker() for _ in range(4)]
        issued = []
        errors = []

        def issue_many(store, offset):
            try:
                for index in range(10):
                    issued.append(store.issue(
                        principal=f"p-{offset}", resource=f"r-{index}", ttl_seconds=60
                    ))
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=issue_many, args=(store, n)) for n, store in enumerate(stores)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertFalse(any(thread.is_alive() for thread in threads), "writer thread stalled")
        self.assertEqual(errors, [])
        self.assertEqual(len(issued), 40)
        self.assertEqual(len(set(issued)), 40)


if __name__ == "__main__":
    unittest.main(verbosity=2)
