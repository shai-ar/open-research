import unittest

from experiments.mcp_bounded_json_depth import measure, nested_array, run


class BoundedJsonDepthHarnessTests(unittest.TestCase):
    def test_nested_array_payload_is_balanced_and_deterministic(self):
        self.assertEqual(nested_array(0), "0")
        self.assertEqual(nested_array(3), "[[[0]]]")
        self.assertEqual(nested_array(3), nested_array(3))

    def test_invalid_depth_is_rejected(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                nested_array(value)

    def test_stdlib_parser_accepts_shallow_fixture(self):
        self.assertEqual(measure(__import__("json").loads, nested_array(3))["result"],
                         "accepted")

    def test_run_reports_each_requested_depth_and_parser(self):
        result = run([1, 3])
        self.assertEqual([row["depth"] for row in result["results"]], [1, 3])
        self.assertIn("stdlib-json", result["parsers_available"])
        self.assertEqual(result["experiment"], "mcp-bounded-json-nesting")


if __name__ == "__main__":
    unittest.main()
