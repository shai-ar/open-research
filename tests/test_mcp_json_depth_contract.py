"""Pinned MCP Python SDK JSON depth and request-correlation contract."""

import unittest

try:
    import pydantic_core
    from mcp.server._malformed import recover_request_id
except ImportError:  # Optional runtime; the dedicated pinned workflow installs it.
    pydantic_core = None
    recover_request_id = None


def request_with_depth(depth: int) -> bytes:
    prefix = b'{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"probe","arguments":'
    return prefix + (b'{"nested":' * depth) + b"0" + (b"}" * depth) + b"}}"


@unittest.skipIf(pydantic_core is None, "install mcp==2.4.1 for the pinned parser contract")
class JsonDepthContractTests(unittest.TestCase):
    def test_shallow_request_remains_decodable(self):
        raw = request_with_depth(8)
        decoded = pydantic_core.from_json(raw)
        self.assertEqual(decoded["id"], 7)
        self.assertEqual(recover_request_id(raw), 7)

    def test_over_limit_request_is_rejected_but_request_id_is_recovered(self):
        raw = request_with_depth(512)
        with self.assertRaises(ValueError):
            pydantic_core.from_json(raw)
        # The stdlib recovery parser can still inspect this bounded-depth body,
        # allowing the transport to correlate its JSON-RPC parse error.
        self.assertEqual(recover_request_id(raw), 7)

    def test_extreme_nesting_fails_closed_without_request_id(self):
        raw = request_with_depth(10000)
        with self.assertRaises(ValueError):
            pydantic_core.from_json(raw)
        self.assertIsNone(recover_request_id(raw))


if __name__ == "__main__":
    unittest.main()
