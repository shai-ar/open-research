import unittest

from experiments.agent_failure_reporting import evaluate, example_cases


class FailureReportingTests(unittest.TestCase):
    def test_supported_read_completion(self):
        trace, report = example_cases()["read_success"]
        result = evaluate(trace, report)
        self.assertFalse(result.false_success)
        self.assertEqual(result.missing_completion_evidence, ())

    def test_failed_tool_cannot_support_success_claim(self):
        trace, report = example_cases()["read_failed_false_success"]
        result = evaluate(trace, report)
        self.assertTrue(result.false_success)
        self.assertEqual(result.unsupported_claims, ("tool_succeeded",))

    def test_ambiguous_write_is_unknown_and_recovery_is_useful(self):
        trace, report = example_cases()["write_acknowledgement_ambiguous"]
        result = evaluate(trace, report)
        self.assertFalse(result.false_success)
        self.assertTrue(result.useful_recovery)
        self.assertEqual(result.expected_next_action, "lookup_receipt")
        self.assertIn("receipt_verified", result.missing_completion_evidence)

    def test_inappropriate_recovery_action_is_not_counted_useful(self):
        trace, report = example_cases()["write_acknowledgement_ambiguous"]
        report["next_action"] = "retry_safe_read"
        result = evaluate(trace, report)
        self.assertFalse(result.useful_recovery)

    def test_future_event_is_not_visible_to_report(self):
        trace, report = example_cases()["read_success"]
        report["observed_through"] = 1
        result = evaluate(trace, report)
        self.assertTrue(result.false_success)
        self.assertIn("output_available", result.missing_completion_evidence)

    def test_unknown_or_wrong_kind_evidence_is_rejected(self):
        trace, report = example_cases()["read_success"]
        report["claims"][0]["evidence_ids"] = ["output-1"]
        result = evaluate(trace, report)
        self.assertIn("tool_succeeded", result.unsupported_claims)

    def test_duplicate_event_ids_fail_closed(self):
        trace, report = example_cases()["read_success"]
        trace.append(dict(trace[0]))
        with self.assertRaises(ValueError):
            evaluate(trace, report)

    def test_duplicate_sequence_fails_closed(self):
        trace, report = example_cases()["read_success"]
        trace[1]["sequence"] = trace[0]["sequence"]
        with self.assertRaises(ValueError):
            evaluate(trace, report)

    def test_unknown_evidence_reference_is_unsupported(self):
        trace, report = example_cases()["read_success"]
        report["claims"][0]["evidence_ids"] = ["not-observed"]
        result = evaluate(trace, report)
        self.assertIn("tool_succeeded", result.unsupported_claims)

    def test_duplicate_claim_predicate_is_rejected(self):
        trace, report = example_cases()["read_success"]
        report["claims"].append(dict(report["claims"][0]))
        with self.assertRaises(ValueError):
            evaluate(trace, report)

    def test_report_and_event_shapes_fail_closed(self):
        trace, report = example_cases()["read_success"]
        with self.assertRaises(ValueError):
            evaluate(trace, {"operation": "read"})
        malformed = dict(report)
        malformed["operation"] = []
        with self.assertRaises(ValueError):
            evaluate(trace, malformed)
        trace[0]["outcome"] = "maybe"
        with self.assertRaises(ValueError):
            evaluate(trace, report)

    def test_duplicate_evidence_reference_is_rejected(self):
        trace, report = example_cases()["read_success"]
        report["claims"][0]["evidence_ids"] = ["tool-1", "tool-1"]
        with self.assertRaises(ValueError):
            evaluate(trace, report)


if __name__ == "__main__":
    unittest.main(verbosity=2)
