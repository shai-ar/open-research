import math
import unittest

from experiments.agent_trajectory_meta_metrics import (
    kl_divergence_bits,
    measure,
    plan_distribution_divergence,
    tool_usage_entropy,
)


class AgentTrajectoryMetaMetricTests(unittest.TestCase):
    def test_uniform_tool_use_has_two_bits_of_entropy(self):
        self.assertAlmostEqual(tool_usage_entropy(["a", "b", "c", "d"]), 2.0)

    def test_repeated_tool_use_has_zero_entropy(self):
        self.assertEqual(tool_usage_entropy(["search"] * 5), 0.0)

    def test_empty_tool_trace_is_undefined(self):
        self.assertIsNone(tool_usage_entropy([]))

    def test_invalid_tool_names_are_rejected(self):
        for calls in (["read", ""], ["read", None], [True]):
            with self.subTest(calls=calls), self.assertRaises(ValueError):
                tool_usage_entropy(calls)

    def test_identical_plan_distributions_have_zero_kl(self):
        plan = {"read": 0.75, "write": 0.25}
        self.assertEqual(kl_divergence_bits(plan, plan), 0.0)

    def test_kl_is_directed(self):
        concentrated = {"read": 1.0, "write": 0.0}
        uniform = {"read": 0.5, "write": 0.5}
        self.assertAlmostEqual(kl_divergence_bits(concentrated, uniform), 1.0)
        self.assertTrue(math.isinf(kl_divergence_bits(uniform, concentrated)))

    def test_mean_adjacent_plan_divergence(self):
        plans = [
            {"a": 0.5, "b": 0.5},
            {"a": 0.75, "b": 0.25},
            {"a": 0.5, "b": 0.5},
        ]
        value, infinite = plan_distribution_divergence(plans)
        self.assertFalse(infinite)
        self.assertAlmostEqual(value, 0.2075187496394219)

    def test_one_plan_has_no_divergence(self):
        self.assertEqual(plan_distribution_divergence([{"a": 1.0}]), (None, False))

    def test_support_loss_is_explicit_not_json_infinity(self):
        value, infinite = plan_distribution_divergence(
            [{"read": 1.0}, {"write": 1.0}]
        )
        self.assertIsNone(value)
        self.assertTrue(infinite)

    def test_invalid_distributions_fail_closed(self):
        invalid = [
            {},
            {"a": 0.8},
            {"a": -0.1, "b": 1.1},
            {"a": float("nan")},
            {"a": True},
            {"": 1.0},
        ]
        for plan in invalid:
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                plan_distribution_divergence([plan, {"a": 1.0}])

    def test_report_is_json_finite_and_distinguishes_undefined(self):
        result = measure([], [{"a": 1.0}])
        self.assertIsNone(result["tool_usage_entropy_bits"])
        self.assertIsNone(result["plan_distribution_divergence_bits"])
        self.assertFalse(result["plan_distribution_divergence_infinite"])
        self.assertEqual(result["tool_call_count"], 0)


if __name__ == "__main__":
    unittest.main()
