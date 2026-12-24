import unittest

from experiments.mcp_fault_persistence import (
    SCENARIOS, matrix, run_scenario,
)


class FaultPersistenceTests(unittest.TestCase):
    def test_matrix_has_fixed_factorial_shape(self):
        rows = matrix(operations=4)
        self.assertEqual(len(rows), 16)
        self.assertEqual(
            {(r.scenario, r.max_attempts, r.idempotency) for r in rows},
            {(s.name, n, key) for s in SCENARIOS
             for n in (1, 3) for key in (False, True)},
        )

    def test_transient_fault_recovers_with_bounded_retry(self):
        row = run_scenario(SCENARIOS[0], operations=5, max_attempts=3)
        self.assertEqual((row.completed, row.attempts, row.exhausted), (5, 10, 0))

    def test_permanent_fault_fails_closed_at_attempt_bound(self):
        row = run_scenario(SCENARIOS[1], operations=5, max_attempts=3)
        self.assertEqual((row.completed, row.attempts, row.exhausted), (0, 15, 5))

    def test_intermittent_fault_recovers_after_two_failures(self):
        row = run_scenario(SCENARIOS[2], operations=5, max_attempts=3)
        self.assertEqual((row.completed, row.attempts, row.exhausted), (5, 15, 0))

    def test_lost_ack_requires_idempotency_to_avoid_duplicate_effects(self):
        unsafe = run_scenario(SCENARIOS[3], operations=5,
                              max_attempts=3, idempotency=False)
        safe = run_scenario(SCENARIOS[3], operations=5,
                            max_attempts=3, idempotency=True)
        self.assertEqual(unsafe.duplicate_effects, 5)
        self.assertEqual(safe.duplicate_effects, 0)
        self.assertEqual((unsafe.completed, safe.completed), (5, 5))

    def test_max_attempts_is_validated(self):
        with self.assertRaises(ValueError):
            run_scenario(SCENARIOS[0], max_attempts=0)

    def test_results_are_deterministic(self):
        self.assertEqual(matrix(), matrix())


if __name__ == "__main__":
    unittest.main()
