import importlib.util
import unittest

import anyio

from experiments.mcp_invalid_input_schema import (
    INVALID_PROPERTIES_TOOL,
    INVALID_TYPE_TOOL,
    VALID_TOOL,
    probe,
)


@unittest.skipUnless(importlib.util.find_spec('mcp') is not None, 'requires the pinned MCP SDK runtime')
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
        self.assertIn('ValidationError', nested_types)
        self.assertIn("inputSchema", nested_messages)
        self.assertEqual(result["returned_tools"], [])

    def test_non_mapping_properties_rejects_entire_listing(self):
        result = anyio.run(probe, [INVALID_PROPERTIES_TOOL, VALID_TOOL])
        self.assertEqual(result["outcome"], "listing_rejected")
        nested_types = {item["type"] for item in result["exception_chain"]}
        nested_messages = " ".join(item["message"] for item in result["exception_chain"])
        self.assertIn('ValidationError', nested_types)
        self.assertIn("inputSchema", nested_messages)
        self.assertEqual(result["returned_tools"], [])


if __name__ == "__main__":
    unittest.main()
