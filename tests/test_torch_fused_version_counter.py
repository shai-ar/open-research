"""Pinned CPU regressions for fused optimizer version-counter behavior."""
import unittest


class FusedOptimizerVersionCounterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import torch  # noqa: F401
        except ImportError:
            raise unittest.SkipTest(
                "requires the pinned CPU PyTorch wheel; run the scoped torch-fused-cpu job"
            )
        from experiments.torch_fused_version_counter import (
            OPTIMIZERS,
            run_case,
            run_state_counter_case,
            run_found_inf_skip_case,
            verify_environment,
        )
        verify_environment()
        cls.optimizers = OPTIMIZERS
        cls.run_case = staticmethod(run_case)
        cls.run_state_counter_case = staticmethod(run_state_counter_case)
        cls.run_found_inf_skip_case = staticmethod(run_found_inf_skip_case)

    def test_unfused_controls_detect_parameter_mutation(self):
        for name in self.optimizers:
            with self.subTest(optimizer=name):
                result = self.run_case(name, fused=False)
                self.assertGreater(result["parameter_version_delta"], 0)
                self.assertIsNotNone(result["second_backward_error"])
                self.assertIn(
                    "modified by an inplace operation",
                    result["second_backward_error"],
                )

    def test_fused_paths_silently_use_mutated_parameter(self):
        for name in self.optimizers:
            with self.subTest(optimizer=name):
                result = self.run_case(name, fused=True)
                self.assertEqual(result["parameter_version_delta"], 0)
                self.assertIsNone(result["second_backward_error"])
                self.assertIsNotNone(result["max_abs_gradient_error"])
                self.assertGreater(result["max_abs_gradient_error"], 0.1)

    def test_reference_gradient_is_two_for_all_optimizers(self):
        for name in self.optimizers:
            with self.subTest(optimizer=name):
                unfused = self.run_case(name, fused=False)
                fused = self.run_case(name, fused=True)
                self.assertEqual(unfused["expected_input_gradient"], 2.0)
                self.assertEqual(fused["expected_input_gradient"], 2.0)


    def test_unfused_optimizer_state_mutations_advance_versions(self):
        for name in self.optimizers:
            with self.subTest(optimizer=name):
                result = self.run_state_counter_case(name, fused=False)
                self.assertTrue(result["state_version_deltas"])
                self.assertTrue(all(delta > 0 for delta in result["state_version_deltas"].values()))

    def test_fused_optimizer_state_mutations_do_not_advance_versions(self):
        for name in self.optimizers:
            with self.subTest(optimizer=name):
                result = self.run_state_counter_case(name, fused=True)
                self.assertTrue(result["state_version_deltas"])
                self.assertEqual(set(result["state_version_deltas"].values()), {0})


    def test_amp_overflow_skip_preserves_values_and_exposes_state_versions(self):
        for name in self.optimizers:
            with self.subTest(optimizer=name):
                result = self.run_found_inf_skip_case(name)
                self.assertEqual(result["parameter_version_delta"], 0)
                self.assertTrue(result["parameter_value_unchanged"])
                self.assertTrue(all(result["state_values_unchanged"].values()))
                self.assertEqual(result["scale_after_overflow"], 32768.0)
                expected = 2 if name in ("Adam", "AdamW") else 0
                self.assertEqual(
                    result["state_version_deltas"].get("step", 0), expected
                )
                self.assertTrue(
                    all(
                        delta == 0
                        for key, delta in result["state_version_deltas"].items()
                        if key != "step"
                    )
                )

    def test_adam_step_counter_remains_observable(self):
        for name in ("Adam", "AdamW", "Adagrad"):
            with self.subTest(optimizer=name):
                fused = self.run_state_counter_case(name, fused=True)
                unfused = self.run_state_counter_case(name, fused=False)
                self.assertEqual(fused["step_counter"], 2)
                self.assertEqual(unfused["step_counter"], 2)


if __name__ == "__main__":
    unittest.main()
