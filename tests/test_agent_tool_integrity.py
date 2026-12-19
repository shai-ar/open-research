import json
from pathlib import Path
import unittest

from experiments.agent_tool_integrity import (
    InventorySandbox, KEY, SCENARIOS, Scenario, ToolFailure, benchmark, execute, parse_reading,
)


class ToolIntegrityTests(unittest.TestCase):
    def pair(self, name):
        case = next(c for c in SCENARIOS if c.name == name)
        return execute(case, verify=False), execute(case, verify=True)

    def test_clean_and_explicit_recoverable_faults(self):
        for name in ("clean", "clean_noop", "explicit_read_timeout", "invalid_shape"):
            with self.subTest(name=name):
                self.assertTrue(all(result.correct_completion for result in self.pair(name)))

    def test_quiet_transient_corruption_can_be_recovered(self):
        for name in ("quiet_transient_low", "quiet_transient_high"):
            with self.subTest(name=name):
                base, guard = self.pair(name)
                self.assertTrue(base.false_acceptance)
                self.assertTrue(guard.correct_completion)
                self.assertEqual(guard.primary_reads, 2)
                self.assertEqual(guard.reference_reads, 2)

    def test_persistent_mismatch_abstains_without_effect(self):
        base, guard = self.pair("quiet_persistent_low")
        self.assertEqual(base.wrong_effects, 1)
        self.assertEqual((guard.status, guard.effects), ("abstained", 0))
        _, guard = self.pair("conflicting_reference")
        self.assertEqual((guard.status, guard.effects), ("abstained", 0))

    def test_correlated_fault_is_explicit_negative_control(self):
        base, guard = self.pair("correlated_wrong_sources")
        self.assertTrue(base.false_acceptance)
        self.assertTrue(guard.false_acceptance)
        self.assertEqual(guard.wrong_effects, 1)

    def test_revision_and_race(self):
        base, guard = self.pair("stale_revision")
        self.assertEqual((base.status, base.effects), ("abstained", 0))
        self.assertTrue(guard.correct_completion)
        for result in self.pair("revision_race"):
            self.assertEqual((result.status, result.effects), ("abstained", 0))

    def test_ack_loss_without_duplicate_or_unproved_success(self):
        for result in self.pair("commit_ack_lost"):
            self.assertTrue(result.correct_completion)
            self.assertEqual((result.effects, result.write_calls, result.receipt_reads), (1, 1, 1))
        for result in self.pair("commit_ack_and_receipt_lost"):
            self.assertEqual((result.status, result.effects, result.write_calls), ("uncertain", 1, 1))
            self.assertFalse(result.correct_completion)

    def test_service_exact_idempotency_and_conflict(self):
        tool = InventorySandbox(Scenario("independent"))
        first = tool.commit(KEY, 1, 15)
        self.assertEqual(tool.commit(KEY, 1, 15), first)
        self.assertEqual(len(tool.effects), 1)
        with self.assertRaises(ToolFailure):
            tool.commit(KEY, 1, 14)

    def test_shape_and_bounds_fail_closed(self):
        for raw in (None, {}, {"stock": True, "revision": 1}, {"stock": -1, "revision": 1}):
            with self.assertRaises(ToolFailure):
                parse_reading(raw)
        with self.assertRaises(ValueError):
            execute(SCENARIOS[0], verify=True, max_reads=0)

    def test_checked_in_result_matches_reproduction(self):
        path = (Path(__file__).resolve().parents[1] / "experiments/results/agent-tool-integrity-2026-12-19.json")
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), benchmark())

    def test_summary_is_consistent_and_exposes_negative_control(self):
        result = benchmark()
        self.assertEqual(len(result["cases"]), 2*len(SCENARIOS))
        for summary in result["summary"].values():
            self.assertEqual(sum(summary[k] for k in ("correct_completions", "false_acceptances",
                             "abstentions", "uncertain")), summary["scenarios"])
            self.assertEqual(summary["duplicate_effects"], 0)
        base = result["summary"]["schema_only"]
        guard = result["summary"]["independent_evidence"]
        self.assertLess(guard["false_acceptances"], base["false_acceptances"])
        self.assertGreater(guard["false_acceptances"], 0)


if __name__ == "__main__":
    unittest.main()
