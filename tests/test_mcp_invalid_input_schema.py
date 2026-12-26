import unittest

import anyio
from pydantic import ValidationError

from experiments.mcp_invalid_input_schema import (
    INVALID_PROPERTIES_TOOL,
    INVALID_TYPE_TOOL,
    VALID_TOOL,
    probe,
)


class InvalidInputSchemaIsolationTests(unittest.TestCase):
    def test_valid_listing_returns_healthy_tool(self):
        result = anyio.run(probe, [VALID_TOOL])
        self.assertEqual(result["outcome"], "listing_returned")
        self.assertEqual(result["returned_tools"], ["healthy"])

    def test_non_object_schema_rejects_entire_listing(self):
        result = anyio.run(probe, [INVALID_TYPE_TOOL, VALID_TOOL])
        self.assertEqual(result["outcome"], "listing_rejected")
        nested_types = {item["type"] for item in result["exception_chain"]}
        nested_messages = " ".join(item["message"] for item in result["exception_chain"])
        self.assertIn(ValidationError.__name__, nested_types)
        self.assertIn("inputSchema", nested_messages)
        self.assertEqual(result["returned_tools"], [])

    def test_non_mapping_properties_rejects_entire_listing(self):
        result = anyio.run(probe, [INVALID_PROPERTIES_TOOL, VALID_TOOL])
        self.assertEqual(result["outcome"], "listing_rejected")
        nested_types = {item["type"] for item in result["exception_chain"]}
        nested_messages = " ".join(item["message"] for item in result["exception_chain"])
        self.assertIn(ValidationError.__name__, nested_types)
        self.assertIn("inputSchema", nested_messages)
        self.assertEqual(result["returned_tools"], [])


if __name__ == "__main__":
    unittest.main()
