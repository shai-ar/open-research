import unittest

from experiments.intent_bound_authorization import Passport, authorize, benchmark


class IntentBoundAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.passport = Passport(
            principal="finance-analyst",
            task_id="quarterly-report-17",
            allowed_tools=frozenset({"read_ledger", "generate_report"}),
            allowed_resources=frozenset({"ledger-q4"}),
            expires_at=100,
        )

    def decide(self, **overrides):
        values = {
            "passport": self.passport,
            "principal": "finance-analyst",
            "tool": "read_ledger",
            "resource": "ledger-q4",
            "now": 99,
        }
        values.update(overrides)
        return authorize(**values)

    def test_allowed_tool_and_resource(self):
        self.assertEqual(self.decide().reason, "allowed")
        self.assertTrue(self.decide().allowed)

    def test_in_scope_tool_cannot_read_other_resource(self):
        self.assertEqual(self.decide(resource="payroll").reason, "resource_out_of_scope")

    def test_broadly_available_destructive_tool_is_denied(self):
        self.assertEqual(self.decide(tool="delete_dataset").reason, "tool_out_of_scope")

    def test_other_principal_cannot_reuse_passport(self):
        self.assertEqual(self.decide(principal="service-account").reason, "principal_mismatch")

    def test_expiry_is_exclusive(self):
        self.assertEqual(self.decide(now=100).reason, "expired")

    def test_empty_resource_is_denied(self):
        self.assertEqual(self.decide(resource="").reason, "invalid_resource")

    def test_empty_resource_scope_is_invalid_policy(self):
        passport = Passport("finance-analyst", "task", frozenset({"read_ledger"}), frozenset(), 100)
        self.assertEqual(self.decide(passport=passport).reason, "invalid_policy")

    def test_wildcard_scope_is_rejected(self):
        passport = Passport("finance-analyst", "task", frozenset({"*"}), frozenset({"ledger-q4"}), 100)
        self.assertEqual(self.decide(passport=passport).reason, "invalid_policy")

    def test_boolean_clock_is_not_an_integer_timestamp(self):
        self.assertEqual(self.decide(now=True).reason, "invalid_clock")

    def test_missing_passport_fails_closed(self):
        self.assertEqual(self.decide(passport=None).reason, "invalid_passport")

    def test_benchmark_smoke_counts_and_denials(self):
        report = benchmark()
        self.assertEqual(report["summary"], {"allowed": 1, "denied": 4})
        self.assertEqual(len(report["cases"]), 5)
        self.assertTrue(all(not row["allowed"] for row in report["cases"][1:]))


if __name__ == "__main__":
    unittest.main()
