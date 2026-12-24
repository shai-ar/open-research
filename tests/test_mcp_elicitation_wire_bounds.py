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

    def test_typed_server_elicitation_enforces_superset_bound(self):
        import anyio
        import mcp_types as types
        from mcp_types.version import LATEST_HANDSHAKE_VERSION
        from mcp.server.connection import Connection
        from mcp.server.session import ServerSession
        from pydantic import ValidationError

        class StubOutbound:
            can_send_request = True

            async def send_raw_request(self, method, params, opts=None):
                self.asserted_method = method
                return {
                    "action": "accept",
                    "content": {"choices": [f"choice-{i}" for i in range(1001)]},
                }

            async def notify(self, method, params, opts=None):
                return None

            async def progress(self, progress, total=None, message=None):
                return None

        outbound = StubOutbound()
        connection = Connection.from_envelope(
            LATEST_HANDSHAKE_VERSION, None, None, outbound=outbound
        )
        session = ServerSession(outbound, connection)

        async def invoke():
            with self.assertRaises(ValidationError):
                await session.elicit_form(
                    "Select values",
                    {"type": "object", "properties": {}},
                )

        anyio.run(invoke)
        self.assertEqual(outbound.asserted_method, "elicitation/create")


    def test_modern_multi_round_trip_client_callback_enforces_bound(self):
        import anyio
        from mcp import Client
        from mcp.server import Server, ServerRequestContext
        from mcp.client import ClientRequestContext
        from mcp.types import (
            CallToolRequestParams, CallToolResult, ElicitRequest,
            ElicitRequestFormParams, ElicitRequestParams, ElicitResult,
            InputRequiredResult, ListToolsResult, PaginatedRequestParams,
            TextContent, Tool,
        )
        from pydantic import ValidationError

        async def list_tools(
            ctx: ServerRequestContext,
            params: PaginatedRequestParams | None,
        ) -> ListToolsResult:
            return ListToolsResult(tools=[Tool(
                name="choose", input_schema={"type": "object"}
            )])

        async def call_tool(
            ctx: ServerRequestContext,
            params: CallToolRequestParams,
        ) -> CallToolResult | InputRequiredResult:
            answer = (params.input_responses or {}).get("choices")
            if not isinstance(answer, ElicitResult):
                return InputRequiredResult(
                    input_requests={"choices": ElicitRequest(
                        params=ElicitRequestFormParams(
                            message="Choose values",
                            requested_schema={
                                "type": "object",
                                "properties": {"choices": {
                                    "type": "array", "items": {"type": "string"}
                                }},
                                "required": ["choices"],
                            },
                        )
                    )},
                    request_state="bounded-list-test",
                )
            return CallToolResult(content=[TextContent(
                type="text", text=str(len(answer.content["choices"]))
            )])

        server = Server(
            "elicitation-boundary",
            on_list_tools=list_tools,
            on_call_tool=call_tool,
        )

        def has_validation_error(error):
            if isinstance(error, ValidationError):
                return True
            if isinstance(error, BaseExceptionGroup):
                return any(has_validation_error(child) for child in error.exceptions)
            return False

        async def invoke(count):
            choices = [f"choice-{index}" for index in range(count)]

            async def elicitation_callback(
                context: ClientRequestContext,
                params: ElicitRequestParams,
            ) -> ElicitResult:
                return ElicitResult(action="accept", content={"choices": choices})

            async with Client(server, elicitation_callback=elicitation_callback) as client:
                self.assertEqual(client.protocol_version, "2026-07-28")
                return await client.call_tool("choose", {})

        async def run_boundaries():
            accepted = await invoke(1000)
            self.assertEqual(accepted.content[0].text, "1000")
            try:
                await invoke(1001)
            except BaseExceptionGroup as error:
                self.assertTrue(has_validation_error(error), repr(error))
            else:
                self.fail("modern client callback accepted 1,001 elicitation choices")

        anyio.run(run_boundaries)


class HarnessInputTests(unittest.TestCase):
    def test_invalid_counts_are_rejected_without_optional_runtime(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                run([value])


if __name__ == "__main__":
    unittest.main()
