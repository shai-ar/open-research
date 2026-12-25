"""Pinned CPU regressions for fused optimizer version-counter behavior."""
import unittest

import torch

from experiments.torch_fused_version_counter import (
    EXPECTED_TORCH_GIT,
    EXPECTED_TORCH_VERSION,
    OPTIMIZERS,
    run_case,
    verify_environment,
)


class FusedOptimizerVersionCounterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verify_environment()
        cls.assertTrue(torch.__version__ == EXPECTED_TORCH_VERSION)
        cls.assertTrue(torch.version.git_version == EXPECTED_TORCH_GIT)

    def test_unfused_controls_detect_parameter_mutation(self):
        for name in OPTIMIZERS:
            with self.subTest(optimizer=name):
                result = run_case(name, fused=False)
                self.assertGreater(result["parameter_version_delta"], 0)
                self.assertIsNotNone(result["second_backward_error"])
                self.assertIn(
                    "modified by an inplace operation",
                    result["second_backward_error"],
                )

    def test_fused_paths_silently_use_mutated_parameter(self):
        for name in OPTIMIZERS:
            with self.subTest(optimizer=name):
                result = run_case(name, fused=True)
                self.assertEqual(result["parameter_version_delta"], 0)
                self.assertIsNone(result["second_backward_error"])
                self.assertIsNotNone(result["max_abs_gradient_error"])
                self.assertGreater(result["max_abs_gradient_error"], 0.1)

    def test_reference_gradient_is_two_for_all_optimizers(self):
        for name in OPTIMIZERS:
            with self.subTest(optimizer=name):
                unfused = run_case(name, fused=False)
                fused = run_case(name, fused=True)
                self.assertEqual(unfused["expected_input_gradient"], 2.0)
                self.assertEqual(fused["expected_input_gradient"], 2.0)


if __name__ == "__main__":
    unittest.main()
