import unittest

from experiments.reward_hack_transmission import comparison, simulate_chain


class RewardHackTransmissionTests(unittest.TestCase):
    def test_no_transmission_stops_after_source(self):
        result = simulate_chain(5, 0.0)
        self.assertEqual(result["prevalence_by_hop"], [1.0, 0.0, 0.0, 0.0, 0.0])
        self.assertEqual(result["expected_exposed_agents"], 1.0)

    def test_perfect_transmission_reaches_entire_chain(self):
        result = simulate_chain(5, 1.0)
        self.assertEqual(result["prevalence_by_hop"], [1.0] * 5)
        self.assertEqual(result["expected_exposed_agents"], 5.0)

    def test_review_gate_reduces_expected_exposure(self):
        result = comparison(6, 0.8, 0.5)
        baseline = result["baseline"]["expected_exposed_agents"]
        reviewed = result["independent_review_gate"]["expected_exposed_agents"]
        self.assertLess(reviewed, baseline)
        self.assertGreater(result["expected_exposure_reduction"], 0.0)

    def test_zero_detection_matches_baseline(self):
        result = comparison(6, 0.8, 0.0)
        self.assertEqual(
            result["baseline"]["prevalence_by_hop"],
            result["independent_review_gate"]["prevalence_by_hop"],
        )

    def test_detection_and_transmission_bounds(self):
        self.assertEqual(simulate_chain(4, 0.7, 1.0)["expected_exposed_agents"], 1.0)
        for args in [(0, 0.5, 0.2), (True, 0.5, 0.2), (3, -0.1, 0.2), (3, 0.5, 1.1)]:
            with self.assertRaises(ValueError):
                simulate_chain(*args)

    def test_non_finite_parameters_are_rejected(self):
        with self.assertRaises(ValueError):
            simulate_chain(3, float("nan"))
        with self.assertRaises(ValueError):
            simulate_chain(3, 0.5, float("inf"))


if __name__ == "__main__":
    unittest.main()
