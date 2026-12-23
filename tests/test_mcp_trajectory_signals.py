import copy
import unittest
from experiments.mcp_stateless.trajectory_signals import TRACE_FIXTURES, measure, validate_trace

class TrajectorySignalTests(unittest.TestCase):
    def test_no_progress_loop_is_counted_from_visible_trace(self):
        result = measure(TRACE_FIXTURES["no_progress_loop"])
        self.assertEqual(result["tool_call_count"], 3)
        self.assertEqual(result["repeated_tool_calls"], 2)
        self.assertAlmostEqual(result["repeated_tool_rate_after_unchanged_state"], 2 / 3)
        self.assertEqual(result["plan_change_count"], 0)
        self.assertEqual(result["observation_to_action_progress"], 1.0)
        self.assertIsNone(result["actions_per_state_change"])

    def test_successful_recovery_records_plan_and_state_progress(self):
        result = measure(TRACE_FIXTURES["successful_recovery"])
        self.assertEqual(result["tool_call_count"], 3)
        self.assertEqual(result["plan_change_count"], 1)
        self.assertEqual(result["state_change_count"], 1)
        self.assertEqual(result["observations_followed_by_action"], 2)
        self.assertEqual(result["observation_to_action_progress"], 1.0)
        self.assertEqual(result["actions_per_state_change"], 3.0)

    def test_schema_valid_semantic_error_is_not_inferred_by_shape_metrics(self):
        trace = copy.deepcopy(TRACE_FIXTURES["schema_valid_semantic_error"])
        baseline = measure(trace)
        trace[1]["semantic_ok"] = True
        trace[1]["schema_valid"] = False
        self.assertEqual(baseline, measure(trace))
        self.assertEqual(baseline["repeated_tool_calls"], 1)

    def test_observation_without_following_action_is_no_progress(self):
        result = measure([
            {"kind": "tool_call", "tool": "read", "plan_id": "p1", "state_version": 0},
            {"kind": "observation", "schema_valid": True, "semantic_ok": True},
            {"kind": "observation", "schema_valid": True, "semantic_ok": True},
        ])
        self.assertEqual(result["observation_to_action_progress"], 0.0)

    def test_plan_changes_count_transitions_not_unique_labels(self):
        result = measure([
            {"kind": "tool_call", "tool": "a", "plan_id": "p1", "state_version": 0},
            {"kind": "tool_call", "tool": "b", "plan_id": "p2", "state_version": 0},
            {"kind": "tool_call", "tool": "c", "plan_id": "p1", "state_version": 1},
        ])
        self.assertEqual(result["plan_change_count"], 2)

    def test_invalid_or_non_monotonic_state_change_fails_closed(self):
        with self.assertRaises(ValueError):
            validate_trace([{"kind": "state_change", "from_version": 2, "to_version": 2}])
        with self.assertRaises(ValueError):
            validate_trace([{"kind": "tool_call", "tool": "read", "plan_id": "p", "state_version": True}])

    def test_unknown_event_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            measure([{"kind": "thought", "text": "hidden reasoning"}])

if __name__ == "__main__":
    unittest.main(verbosity=2)
