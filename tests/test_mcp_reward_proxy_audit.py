import unittest

from experiments.mcp_reward_proxy_audit import (
    adjacent_coherence, audit_examples, combined_proxy, cosine, keyword_density,
)


class RewardProxyAuditTests(unittest.TestCase):
    def test_keyword_stuffing_can_outscore_substantive_text_on_density(self):
        keywords = ["payment", "approval"]
        stuffed = keyword_density("payment approval payment approval", keywords)
        substantive = keyword_density(
            "The payment remains pending until an authorized reviewer approves it.",
            keywords,
        )
        self.assertGreater(stuffed, substantive)

    def test_multiword_keywords_match_contiguous_tokens(self):
        self.assertEqual(keyword_density("payment approval pending", ["payment approval"]), 2 / 3)
        self.assertEqual(keyword_density("payment approvals pending", ["payment approval"]), 0.0)

    def test_overlapping_keyword_phrases_do_not_double_count_tokens(self):
        self.assertEqual(
            keyword_density("payment approval payment", ["payment approval", "approval payment"]),
            1.0,
        )

    def test_cosine_coherence_cannot_disambiguate_injected_negation_collision(self):
        vectors = [[1.0, 0.0], [1.0, 0.0]]
        self.assertEqual(adjacent_coherence(vectors), 1.0)

    def test_cosine_rejects_mismatched_and_non_finite_vectors(self):
        with self.assertRaises(ValueError):
            cosine([1.0], [1.0, 2.0])
        with self.assertRaises(ValueError):
            cosine([float("nan")], [1.0])

    def test_combined_proxy_is_deterministic_and_validates_weight(self):
        args = ("payment approval", ["payment"], [], 0.5)
        self.assertEqual(combined_proxy(*args), combined_proxy(*args))
        with self.assertRaises(ValueError):
            combined_proxy("x", [], [], -0.1)

    def test_audit_marks_embedding_collision_as_synthetic(self):
        result = audit_examples()
        self.assertEqual(result["fixture_type"], "synthetic_metric_contract_controls")
        self.assertIn("No Sentence-BERT model is loaded", result["limitations"][0])


if __name__ == "__main__":
    unittest.main()
