"""Native MCP session schema-refresh patch regression on an exact SDK checkout."""
import unittest

from mcp import Client
from mcp.server import Server
import mcp_types as types


def make_server(*, mode="pages", invalid=True):
    listing_calls = []
    invocations = []
    first = types.Tool(name="first", input_schema={"type": "object"})
    schema = {
        "type": "object",
        "properties": {"count": {"type": "integer"}},
        "required": ["count"],
        "additionalProperties": False,
    }
    late = types.Tool(name="late", input_schema={"type": "object"}, output_schema=schema)

    async def list_tools(ctx, params):
        cursor = params.cursor if params else None
        listing_calls.append(cursor)
        if mode == "single":
            return types.ListToolsResult(tools=[first, late])
        if mode == "loop":
            return types.ListToolsResult(tools=[first], next_cursor="next")
        if mode == "empty_cursor":
            if cursor is None:
                return types.ListToolsResult(tools=[first], next_cursor="")
            return types.ListToolsResult(tools=[late])
        if mode == "repeat_empty_cursor":
            return types.ListToolsResult(tools=[first], next_cursor="")
        if mode == "cap":
            number = 0 if cursor is None else int(cursor.removeprefix("page-"))
            return types.ListToolsResult(tools=[first], next_cursor=f"page-{number + 1}")
        if mode == "last_page":
            if cursor is None:
                return types.ListToolsResult(tools=[first], next_cursor="page-1")
            number = int(cursor.removeprefix("page-"))
            if number < 31:
                return types.ListToolsResult(tools=[first], next_cursor=f"page-{number + 1}")
            return types.ListToolsResult(tools=[late])
        if cursor is None:
            return types.ListToolsResult(tools=[first], next_cursor="next")
        return types.ListToolsResult(tools=[late])

    async def call_tool(ctx, params):
        invocations.append(params.name)
        value = "not-an-integer" if invalid else 4
        return types.CallToolResult(content=[], structured_content={"count": value})

    return (
        Server("native-page-two-patch", on_list_tools=list_tools, on_call_tool=call_tool),
        listing_calls,
        invocations,
    )


class NativePageTwoSchemaRefreshTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_call_rejects_invalid_structured_result_on_page_two(self):
        server, cursors, calls = make_server()
        async with Client(server) as client:
            with self.assertRaisesRegex(RuntimeError, "Invalid structured content"):
                await client.call_tool("late", {})
        self.assertEqual(cursors, [None, "next"])
        self.assertEqual(calls, ["late"])

    async def test_native_call_accepts_valid_structured_result_on_page_two(self):
        server, cursors, calls = make_server(invalid=False)
        async with Client(server) as client:
            result = await client.call_tool("late", {})
        self.assertEqual(result.structured_content, {"count": 4})
        self.assertEqual(cursors, [None, "next"])
        self.assertEqual(calls, ["late"])

    async def test_single_page_listing_remains_single_request(self):
        server, cursors, calls = make_server(mode="single")
        async with Client(server) as client:
            with self.assertRaisesRegex(RuntimeError, "Invalid structured content"):
                await client.call_tool("late", {})
        self.assertEqual(cursors, [None])
        self.assertEqual(calls, ["late"])

    async def test_repeated_cursor_fails_closed(self):
        server, cursors, calls = make_server(mode="loop")
        async with Client(server) as client:
            with self.assertRaisesRegex(RuntimeError, "repeated a pagination cursor"):
                await client.call_tool("late", {})
        self.assertEqual(cursors, [None, "next"])
        self.assertEqual(calls, ["late"])

    async def test_empty_cursor_is_forwarded_unchanged(self):
        server, cursors, calls = make_server(mode="empty_cursor", invalid=False)
        async with Client(server) as client:
            result = await client.call_tool("late", {})
        self.assertEqual(result.structured_content, {"count": 4})
        self.assertEqual(cursors, [None, ""])
        self.assertEqual(calls, ["late"])

    async def test_repeated_empty_cursor_reports_tool_already_ran(self):
        server, cursors, calls = make_server(mode="repeat_empty_cursor")
        async with Client(server) as client:
            with self.assertRaisesRegex(RuntimeError, "Tool late ran.*repeated a pagination cursor"):
                await client.call_tool("late", {})
        self.assertEqual(cursors, [None, ""])
        self.assertEqual(calls, ["late"])

    async def test_page_limit_fails_closed(self):
        server, cursors, calls = make_server(mode="cap")
        async with Client(server) as client:
            with self.assertRaisesRegex(RuntimeError, "exceeded 32 pages"):
                await client.call_tool("late", {})
        self.assertEqual(len(cursors), 32)
        self.assertEqual(calls, ["late"])

    async def test_schema_on_final_allowed_page_is_validated(self):
        server, cursors, calls = make_server(mode="last_page", invalid=False)
        async with Client(server) as client:
            result = await client.call_tool("late", {})
        self.assertEqual(result.structured_content, {"count": 4})
        self.assertEqual(len(cursors), 32)
        self.assertEqual(cursors[0], None)
        self.assertEqual(cursors[-1], "page-31")
        self.assertEqual(calls, ["late"])

    async def test_validation_opt_out_skips_schema_refresh(self):
        server, cursors, calls = make_server()
        async with Client(server, validate_tool_results=False) as client:
            result = await client.call_tool("late", {})
        self.assertEqual(result.structured_content, {"count": "not-an-integer"})
        self.assertEqual(cursors, [])
        self.assertEqual(calls, ["late"])


if __name__ == "__main__":
    unittest.main()
