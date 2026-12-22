"""CPU-only negative controls for stateless MCP application handles."""
from __future__ import annotations

import math
import unittest

from handle_authority import HandleDenied, InMemoryHandleAuthority


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class PrincipalHandleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = FakeClock()
        self.authority = InMemoryHandleAuthority(
            secret=b"s" * 32,
            clock=self.clock,
            token_factory=iter(("opaque-one", "opaque-two", "opaque-three")).__next__,
        )

    def test_owner_can_resolve_handle_and_token_is_not_resource_identifier(self):
        token = self.authority.issue(
            principal="tenant-a:user-1", resource="workflow-42", ttl_seconds=30
        )
        self.assertEqual(token, "opaque-one")
        self.assertNotEqual(token, "workflow-42")
        self.assertEqual(
            self.authority.resolve(token=token, principal="tenant-a:user-1"),
            "workflow-42",
        )

    def test_unicode_principal_can_resolve_and_revoke_handle(self):
        principal = "tenant-Å:user-雪"
        token = self.authority.issue(
            principal=principal, resource="workflow-unicode", ttl_seconds=30
        )
        self.assertEqual(
            self.authority.resolve(token=token, principal=principal),
            "workflow-unicode",
        )
        with self.assertRaises(HandleDenied):
            self.authority.resolve(token=token, principal=principal + "-other")
        self.authority.revoke(token=token, principal=principal)
        with self.assertRaises(HandleDenied):
            self.authority.resolve(token=token, principal=principal)

    def test_cross_principal_read_is_denied_without_disclosing_existence(self):
        token = self.authority.issue(
            principal="tenant-a:user-1", resource="workflow-42", ttl_seconds=30
        )
        with self.assertRaises(HandleDenied) as denied:
            self.authority.resolve(token=token, principal="tenant-b:user-1")
        with self.assertRaises(HandleDenied) as unknown:
            self.authority.resolve(token="not-issued", principal="tenant-b:user-1")
        self.assertEqual(str(denied.exception), str(unknown.exception))

    def test_cross_principal_revocation_is_denied_and_owner_can_revoke(self):
        token = self.authority.issue(
            principal="tenant-a:user-1", resource="approval-9", ttl_seconds=30
        )
        with self.assertRaises(HandleDenied):
            self.authority.revoke(token=token, principal="tenant-b:user-1")
        self.assertEqual(
            self.authority.resolve(token=token, principal="tenant-a:user-1"),
            "approval-9",
        )
        self.authority.revoke(token=token, principal="tenant-a:user-1")
        with self.assertRaises(HandleDenied):
            self.authority.resolve(token=token, principal="tenant-a:user-1")

    def test_expiry_is_checked_at_resolution_and_revocation(self):
        token = self.authority.issue(
            principal="tenant-a:user-1", resource="job-7", ttl_seconds=5
        )
        self.clock.now += 5
        with self.assertRaises(HandleDenied):
            self.authority.resolve(token=token, principal="tenant-a:user-1")
        with self.assertRaises(HandleDenied):
            self.authority.revoke(token=token, principal="tenant-a:user-1")

    def test_invalid_inputs_fail_closed(self):
        with self.assertRaises(ValueError):
            self.authority.issue(principal="", resource="x", ttl_seconds=1)
        with self.assertRaises(ValueError):
            self.authority.issue(principal="p", resource="x", ttl_seconds=0)
        with self.assertRaises(ValueError):
            InMemoryHandleAuthority(secret=b"short")
        with self.assertRaises(HandleDenied):
            self.authority.resolve(token="", principal="p")

    def test_non_finite_and_non_positive_lifetimes_are_rejected(self):
        for ttl in (0, -1, math.nan, math.inf, -math.inf, True, 10**1000):
            with self.subTest(ttl=str(ttl)[:24]), self.assertRaises(ValueError):
                self.authority.issue(principal="p", resource="r", ttl_seconds=ttl)

    def test_overflowed_expiry_and_non_finite_clock_are_rejected(self):
        self.clock.now = 1e308
        with self.assertRaises(ValueError):
            self.authority.issue(principal="p", resource="r", ttl_seconds=1e308)
        self.clock.now = math.nan
        with self.assertRaises(ValueError):
            self.authority.issue(principal="p", resource="r", ttl_seconds=1)

    def test_invalid_clock_after_issue_fails_closed_for_resolve_and_revoke(self):
        for invalid_now in (math.nan, math.inf, -math.inf, True, "100", 10**1000):
            with self.subTest(invalid_now=repr(invalid_now)):
                clock = FakeClock()
                authority = InMemoryHandleAuthority(
                    secret=b"t" * 32,
                    clock=clock,
                    token_factory=lambda: "opaque-runtime-clock",
                )
                token = authority.issue(
                    principal="tenant-a:user-1", resource="workflow-99", ttl_seconds=30
                )
                clock.now = invalid_now
                with self.assertRaises(ValueError):
                    authority.resolve(token=token, principal="tenant-a:user-1")
                with self.assertRaises(ValueError):
                    authority.revoke(token=token, principal="tenant-a:user-1")
                clock.now = 101.0
                self.assertEqual(
                    authority.resolve(token=token, principal="tenant-a:user-1"),
                    "workflow-99",
                )

    def test_ttl_below_clock_resolution_is_rejected_without_storing_handle(self):
        self.clock.now = 1e16
        with self.assertRaisesRegex(ValueError, "below clock resolution"):
            self.authority.issue(principal="p", resource="r", ttl_seconds=1.0)
        self.assertEqual(self.authority._records, {})

    def test_token_factory_must_return_non_empty_string(self):
        authority = InMemoryHandleAuthority(
            secret=b"s" * 32, clock=self.clock, token_factory=lambda: None
        )
        with self.assertRaises(ValueError):
            authority.issue(principal="p", resource="r", ttl_seconds=1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
