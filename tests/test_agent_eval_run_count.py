import math
import unittest

from experiments.agent_eval_run_count import build_report, pairwise_misranking_probability


class AgentEvalRunCountTests(unittest.TestCase):
    def test_perfect_separation_has_zero_misranking(self):
        self.assertEqual(pairwise_misranking_probability(1.0, 0.0, 5), 0.0)

    def test_single_run_matches_independent_bernoulli_probability(self):
        a, b = 0.8, 0.3
        self.assertAlmostEqual(pairwise_misranking_probability(a, b, 1),
                               (1 - a) + a * b)

    def test_more_runs_reduce_risk_for_fixed_separation(self):
        risks = [pairwise_misranking_probability(0.72, 0.68, n)
                 for n in (1, 5, 20, 100)]
        self.assertEqual(risks, sorted(risks, reverse=True))

    def test_extreme_probabilities_remain_finite_at_large_run_count(self):
        value = pairwise_misranking_probability(0.9999, 0.9998, 10000)
        self.assertTrue(math.isfinite(value))
        self.assertGreaterEqual(value, 0.0)
        self.assertLessEqual(value, 1.0)

    def test_report_is_deterministic_and_explicit_about_assumptions(self):
        first = build_report(0.72, 0.68, [1, 5, 10])
        self.assertEqual(first, build_report(0.72, 0.68, [1, 5, 10]))
        self.assertTrue(first["assumptions"]["independent_runs"])
        self.assertEqual([x["runs_per_configuration"] for x in first["results"]],
                         [1, 5, 10])

    def test_rejects_nonfinite_and_invalid_probabilities(self):
        for args in ((float("nan"), 0.2, 5), (0.2, 0.3, 5),
                     (1.1, 0.1, 5), (0.8, -0.1, 5), (True, 0.1, 5)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                pairwise_misranking_probability(*args)

    def test_rejects_invalid_run_counts(self):
        for runs in (0, -1, 1.5, True, 10001):
            with self.subTest(runs=runs), self.assertRaises(ValueError):
                pairwise_misranking_probability(0.8, 0.2, runs)


if __name__ == "__main__":
    unittest.main()
