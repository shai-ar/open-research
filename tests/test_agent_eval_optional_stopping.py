import math
import unittest

from experiments.agent_eval_optional_stopping import (
    sequential_false_positive_probability,
)


class OptionalStoppingRiskTests(unittest.TestCase):
    def test_one_look_matches_direct_binomial_enumeration(self):
        p = 0.5
        n = 8
        z = 1.0
        se = math.sqrt(2 * p * (1 - p) / n)
        expected = 0.0
        from math import comb
        for a in range(n + 1):
            for b in range(n + 1):
                if abs(a - b) / (n * se) >= z:
                    expected += comb(n, a) * p**a * (1-p)**(n-a) * comb(n, b) * p**b * (1-p)**(n-b)
        self.assertAlmostEqual(
            sequential_false_positive_probability(p, [n], z), expected, places=12
        )

    def test_repeated_looks_cannot_reduce_crossing_probability(self):
        one = sequential_false_positive_probability(0.5, [20])
        repeated = sequential_false_positive_probability(0.5, [5, 10, 15, 20])
        self.assertGreaterEqual(repeated, one)

    def test_duplicate_look_is_rejected(self):
        with self.assertRaises(ValueError):
            sequential_false_positive_probability(0.5, [5, 5])

    def test_unsorted_look_is_rejected(self):
        with self.assertRaises(ValueError):
            sequential_false_positive_probability(0.5, [10, 5])

    def test_degenerate_null_has_no_crossing(self):
        self.assertEqual(sequential_false_positive_probability(0.0, [5]), 0.0)
        self.assertEqual(sequential_false_positive_probability(1.0, [5]), 0.0)

    def test_subnormal_null_rate_does_not_underflow_standard_error(self):
        smallest_positive = math.nextafter(0.0, 1.0)
        result = sequential_false_positive_probability(
            smallest_positive, [1, 2, 4, 8], 1.96
        )
        self.assertTrue(math.isfinite(result))
        self.assertGreaterEqual(result, 0.0)
        self.assertLessEqual(result, 1.0)

    def test_large_look_is_bounded(self):
        with self.assertRaises(ValueError):
            sequential_false_positive_probability(0.5, [501])

    def test_invalid_probability_and_threshold_are_rejected(self):
        for p in (-0.1, 1.1, float("nan")):
            with self.assertRaises(ValueError):
                sequential_false_positive_probability(p, [5])
        with self.assertRaises(ValueError):
            sequential_false_positive_probability(0.5, [5], 0.0)


if __name__ == "__main__":
    unittest.main()
