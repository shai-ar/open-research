import math
import unittest

from experiments.agent_eval_correlated_run_risk import (
    beta_binomial_pmf,
    pairwise_misranking_probability,
)


class CorrelatedAgentEvalRiskTests(unittest.TestCase):
    def test_pmf_is_normalized_and_nonnegative(self):
        for rho in (0.0, 0.1, 0.5, 0.99, 1.0):
            values = beta_binomial_pmf(40, 0.72, rho)
            self.assertTrue(all(value >= 0.0 for value in values))
            self.assertAlmostEqual(math.fsum(values), 1.0, places=12)

    def test_zero_correlation_matches_binomial_baseline(self):
        self.assertAlmostEqual(
            pairwise_misranking_probability(0.72, 0.68, 20, 0.0, 0.0),
            0.45813734783406906,
            places=12,
        )

    def test_one_run_is_independent_of_within_config_correlation(self):
        expected = (1.0 - 0.72) + 0.72 * 0.68
        for rho_better, rho_worse in ((0.0, 0.0), (0.2, 0.8), (1.0, 1.0)):
            self.assertAlmostEqual(
                pairwise_misranking_probability(
                    0.72, 0.68, 1, rho_better, rho_worse
                ),
                expected,
                places=12,
            )

    def test_perfect_correlation_has_closed_form(self):
        expected = 1.0 - 0.72 + 0.72 * 0.68
        self.assertAlmostEqual(
            pairwise_misranking_probability(0.72, 0.68, 100, 1.0, 1.0),
            expected,
            places=12,
        )

    def test_positive_correlation_can_preserve_ranking_risk_at_large_n(self):
        independent = pairwise_misranking_probability(0.72, 0.68, 100, 0.0, 0.0)
        correlated = pairwise_misranking_probability(0.72, 0.68, 100, 0.5, 0.5)
        self.assertGreater(correlated, independent)
        self.assertAlmostEqual(correlated, 0.48492516576401695, places=12)

    def test_different_configuration_correlations_are_supported(self):
        value = pairwise_misranking_probability(0.72, 0.68, 20, 0.1, 0.7)
        self.assertTrue(math.isfinite(value))
        self.assertGreaterEqual(value, 0.0)
        self.assertLessEqual(value, 1.0)

    def test_small_correlation_remains_numerically_stable(self):
        values = beta_binomial_pmf(10000, 0.72, 1e-8)
        self.assertAlmostEqual(math.fsum(values), 1.0, places=10)
        self.assertTrue(all(math.isfinite(value) for value in values))

    def test_invalid_inputs_fail_closed(self):
        for args in (
            (True, 0.2, 5, 0.1, 0.1),
            (0.7, 0.7, 5, 0.1, 0.1),
            (0.8, 0.2, 0, 0.1, 0.1),
            (0.8, 0.2, 5, float("nan"), 0.1),
            (0.8, 0.2, 5, 0.1, 1.1),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                pairwise_misranking_probability(*args)


if __name__ == "__main__":
    unittest.main()
