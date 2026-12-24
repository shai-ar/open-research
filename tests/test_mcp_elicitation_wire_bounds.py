import importlib.util
import unittest

from experiments.mcp_elicitation_wire_bounds import load_models, run, validate


@unittest.skipUnless(importlib.util.find_spec("mcp_types"),
                     "requires the pinned MCP runtime environment")
class McpElicitationWireBoundsTests(unittest.TestCase):
    def test_below_and_at_limit_are_accepted_by_all_models(self):
        for name, model in load_models().items():
            for count in (999, 1000):
                with self.subTest(model=name, count=count):
                    self.assertEqual(validate(model, count)["result"], "accepted")

    def test_superset_rejects_over_limit(self):
        self.assertEqual(validate(load_models()["version_superset"], 1001)["result"],
                         "rejected")

    def test_revision_specific_wire_models_are_measured_separately(self):
        results = run([1000, 1001])["results"]
        self.assertEqual([row["choices"] for row in results], [1000, 1001])
        self.assertEqual(results[1]["models"]["version_superset"]["result"],
                         "rejected")
        for version in ("wire_2025_11_25", "wire_2026_07_28"):
            self.assertEqual(results[1]["models"][version]["result"], "accepted")


class HarnessInputTests(unittest.TestCase):
    def test_invalid_counts_are_rejected_without_optional_runtime(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                run([value])


if __name__ == "__main__":
    unittest.main()
