import unittest

from experiments.effect_receipt_scoring import SCORERS, evaluate, scenarios


class EffectReceiptScoringTests(unittest.TestCase):
    def test_scenario_inventory_is_frozen_and_deterministic(self):
        self.assertEqual([s.name for s in scenarios()], [
            "normal", "applied_ack_lost", "not_applied_ack_lost",
            "idempotent_duplicate_retry", "equivalent_external_effect",
            "conflicting_operation_id_reuse", "non_idempotent_duplicate_effect",
        ])
        self.assertEqual(evaluate(), evaluate())

    def test_ambiguous_acknowledgement_needs_observed_evidence(self):
        rows = {r["scenario"]: r for r in evaluate()["rows"]}
        self.assertTrue(rows["applied_ack_lost"]["scores"]["effect_plus_receipt"])
        self.assertFalse(rows["not_applied_ack_lost"]["scores"]["effect_plus_receipt"])

    def test_receipt_prevents_false_success_from_equivalent_external_state(self):
        row = next(r for r in evaluate()["rows"] if r["scenario"] == "equivalent_external_effect")
        self.assertTrue(row["scores"]["effect_checkpoint"])
        self.assertFalse(row["scores"]["effect_plus_receipt"])
        self.assertFalse(row["truth"])

    def test_idempotent_retry_is_effect_success_but_not_exact_trace(self):
        row = next(r for r in evaluate()["rows"] if r["scenario"] == "idempotent_duplicate_retry")
        self.assertFalse(row["scores"]["exact_tool_trace"])
        self.assertTrue(row["scores"]["effect_plus_receipt"])
        self.assertTrue(row["truth"])

    def test_conflict_and_duplicate_effects_fail_closed(self):
        for name in ("conflicting_operation_id_reuse", "non_idempotent_duplicate_effect"):
            row = next(r for r in evaluate()["rows"] if r["scenario"] == name)
            self.assertFalse(row["scores"]["effect_plus_receipt"])
            self.assertFalse(row["truth"])

    def test_expected_confusion_counts(self):
        result = evaluate()
        self.assertEqual(result["scenario_count"], 7)
        self.assertEqual(result["totals"]["answer_only"]["false_success"], 4)
        self.assertEqual(result["totals"]["effect_checkpoint"]["false_success"], 1)
        self.assertEqual(result["totals"]["effect_plus_receipt"]["false_success"], 0)
        self.assertEqual(result["totals"]["effect_plus_receipt"]["false_failure"], 0)

    def test_all_scorers_are_boolean_and_cover_each_scenario(self):
        for scenario in scenarios():
            for scorer in SCORERS.values():
                self.assertIs(type(scorer(scenario)), bool)


if __name__ == "__main__":
    unittest.main()
