"""Repository-discovered wrapper for the stateless MCP handle contract."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / "mcp_stateless"))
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

    def test_owner_can_resolve_handle(self):
        token = self.authority.issue(principal="tenant-a:user-1", resource="workflow-42", ttl_seconds=30)
        self.assertEqual(self.authority.resolve(token=token, principal="tenant-a:user-1"), "workflow-42")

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
        token = self.authority.issue(principal="tenant-a:user-1", resource="workflow-42", ttl_seconds=30)
        with self.assertRaises(HandleDenied) as denied:
            self.authority.resolve(token=token, principal="tenant-b:user-1")
        with self.assertRaises(HandleDenied) as unknown:
            self.authority.resolve(token="not-issued", principal="tenant-b:user-1")
        self.assertEqual(str(denied.exception), str(unknown.exception))

    def test_cross_principal_revocation_is_denied_and_owner_can_revoke(self):
        token = self.authority.issue(principal="tenant-a:user-1", resource="approval-9", ttl_seconds=30)
        with self.assertRaises(HandleDenied):
            self.authority.revoke(token=token, principal="tenant-b:user-1")
        self.assertEqual(self.authority.resolve(token=token, principal="tenant-a:user-1"), "approval-9")
        self.authority.revoke(token=token, principal="tenant-a:user-1")
        with self.assertRaises(HandleDenied):
            self.authority.resolve(token=token, principal="tenant-a:user-1")

    def test_expiry_is_checked_at_resolution_and_revocation(self):
        token = self.authority.issue(principal="tenant-a:user-1", resource="job-7", ttl_seconds=5)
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
