import unittest
from experiments.mcp_stateless.oracle_reliability import execute, run, scenarios, summarize

class OracleReliabilityTests(unittest.TestCase):
    def test_seeded_fixture_is_reproducible(self):
        self.assertEqual(scenarios(), scenarios())
        self.assertEqual(sum(x["first_result"] != x["expected"] for x in scenarios()), 20)

    def test_all_primary_responses_are_schema_valid(self):
        rows = run()
        self.assertEqual(len(rows), 401)
        self.assertTrue(all(x["schema_valid"] for x in rows))

    def test_oracle_and_blind_retry(self):
        s = {x["arm"]: x for x in summarize(run())}
        self.assertEqual(s["no_oracle"]["false_commits"], 20)
        self.assertEqual(s["oracle_blind_retry"]["false_commits"], 0)
        self.assertEqual(s["oracle_blind_retry"]["correct_completions"], 80)
        self.assertEqual(s["oracle_blind_retry"]["retries"], 20)

    def test_typed_feedback_recovers_all_fixture_operations(self):
        s = {x["arm"]: x for x in summarize(run())}
        self.assertEqual(s["oracle_typed_feedback"]["correct_completions"], 100)
        self.assertEqual(s["oracle_typed_feedback"]["false_commits"], 0)
        self.assertEqual(s["oracle_typed_feedback"]["retries"], 20)

    def test_lost_ack_replay_is_idempotent_in_the_fixture(self):
        s = {x["arm"]: x for x in summarize(run())}
        self.assertEqual(s["oracle_lost_ack_replay"]["correct_completions"], 100)
        self.assertEqual(s["oracle_lost_ack_replay"]["lost_ack_replays"], 100)
        self.assertEqual(s["oracle_lost_ack_replay"]["side_effect_count"], 100)
        self.assertEqual(s["oracle_lost_ack_replay"]["duplicate_side_effects"], 0)

    def test_unavailable_oracle_fails_closed(self):
        s = {x["arm"]: x for x in summarize(run())}
        self.assertEqual(s["oracle_unavailable_negative_control"]["correct_completions"], 0)
        self.assertEqual(s["oracle_unavailable_negative_control"]["false_commits"], 0)

    def test_unknown_arm_is_rejected(self):
        with self.assertRaises(ValueError):
            execute("unknown", scenarios(trials=1)[0])

if __name__ == "__main__":
    unittest.main(verbosity=2)
