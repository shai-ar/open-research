"""Bound the automatic MCP 2026-07-28 multi-round-trip client driver."""
import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("mcp"),
                     "requires the pinned MCP runtime environment")
class MultiRoundTripLimitTests(unittest.TestCase):
    def test_explicit_limit_stops_before_an_unbounded_retry(self):
        import anyio
        from mcp import Client
        from mcp.client._input_required import InputRequiredRoundsExceededError
        from mcp.client.session import ClientRequestContext
        from mcp.server import Server, ServerRequestContext
        from mcp.types import (
            CallToolRequestParams, CallToolResult, ElicitRequest,
            ElicitRequestFormParams, ElicitRequestParams, ElicitResult,
            InputRequiredResult, ListToolsResult, PaginatedRequestParams, Tool,
        )

        calls, callbacks = [], []
        async def list_tools(ctx: ServerRequestContext, params: PaginatedRequestParams | None):
            return ListToolsResult(tools=[Tool(name="bounded", input_schema={"type": "object"})])
        async def call_tool(ctx: ServerRequestContext, params: CallToolRequestParams) -> CallToolResult | InputRequiredResult:
            calls.append({"name": params.name, "arguments": params.arguments, "state": params.request_state})
            return InputRequiredResult(input_requests={"approval": ElicitRequest(
                params=ElicitRequestFormParams(message="Confirm bounded test",
                    requested_schema={"type":"object","properties":{"approved":{"type":"boolean"}},"required":["approved"]})
            )}, request_state=f"opaque-state:{len(calls)}")
        async def elicitation_callback(context: ClientRequestContext, params: ElicitRequestParams):
            callbacks.append(params)
            return ElicitResult(action="accept", content={"approved": True})
        server = Server("mrtr-round-limit", on_list_tools=list_tools, on_call_tool=call_tool)
        async def exercise():
            async with Client(server, elicitation_callback=elicitation_callback,
                              input_required_max_rounds=2) as client:
                self.assertEqual(client.protocol_version, "2026-07-28")
                with self.assertRaises(InputRequiredRoundsExceededError) as raised:
                    await client.call_tool("bounded", {"fixed":"argument"})
                self.assertEqual(raised.exception.max_rounds, 2)
        anyio.run(exercise)
        self.assertEqual(len(calls), 3)
        self.assertEqual(len(callbacks), 2)
        self.assertEqual([row["state"] for row in calls],
                         [None, "opaque-state:1", "opaque-state:2"])
        self.assertTrue(all(row["name"] == "bounded" for row in calls))
        self.assertTrue(all(row["arguments"] == {"fixed":"argument"} for row in calls))

    def test_default_round_limit_is_ten(self):
        from mcp import Client
        from mcp.client._input_required import DEFAULT_INPUT_REQUIRED_MAX_ROUNDS
        from mcp.server import Server
        self.assertEqual(DEFAULT_INPUT_REQUIRED_MAX_ROUNDS, 10)
        self.assertEqual(Client(Server("default-limit")).input_required_max_rounds, 10)


if __name__ == "__main__":
    unittest.main()
