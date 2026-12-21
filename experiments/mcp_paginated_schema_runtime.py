"""Independent in-memory MCP page-two validation regression and caller guard.

No transport network requests or real tools execute. The guard is for a stable
serial client session; it does not change or patch upstream SDK internals.
"""
import asyncio
import unittest

from mcp import Client
from mcp.server import Server
import mcp_types as types


class ListingError(RuntimeError):
    pass


async def guarded_call(client, name, arguments, *, max_pages=32):
    """Populate every schema before any tool call, with bounded cursor traversal."""
    if type(max_pages) is not int or max_pages < 1:
        raise ValueError("positive page limit required")
    if not client.validate_tool_results:
        raise ListingError("client result validation must be enabled")
    cursor = None
    visited = set()
    names = set()
    for _ in range(max_pages):
        if cursor in visited:
            raise ListingError("repeated listing cursor")
        visited.add(cursor)
        page = await client.list_tools(cursor=cursor, cache_mode="bypass")
        for tool in page.tools:
            if tool.name in names:
                raise ListingError("ambiguous duplicate tool name")
            names.add(tool.name)
        cursor = page.next_cursor
        if cursor is None:
            if name not in names:
                raise ListingError("tool not present in complete listing")
            return await client.call_tool(name, arguments)
    raise ListingError("listing page limit exceeded")


def scenario(*, invalid=True, cycle=False, duplicate=False):
    listing_calls = []
    invocations = []
    first = types.Tool(name="first", input_schema={"type": "object"})
    schema = {"type": "object", "properties": {"count": {"type": "integer"}},
              "required": ["count"], "additionalProperties": False}
    late = types.Tool(name="late", input_schema={"type": "object"}, output_schema=schema)

    async def list_tools(ctx, params):
        cursor = params.cursor if params else None
        listing_calls.append(cursor)
        if cursor is None:
            return types.ListToolsResult(tools=[first], next_cursor="next")
        if duplicate:
            return types.ListToolsResult(tools=[first, late])
        if cycle:
            return types.ListToolsResult(tools=[late], next_cursor="next")
        return types.ListToolsResult(tools=[late])

    async def call_tool(ctx, params):
        invocations.append(params.name)
        return types.CallToolResult(content=[],
            structured_content={"count": "bad" if invalid else 4})
    return Server("two-page-test", on_list_tools=list_tools, on_call_tool=call_tool), listing_calls, invocations


class PaginationContract(unittest.IsolatedAsyncioTestCase):
    async def test_unlisted_page_two_negative_control(self):
        server, cursors, calls = scenario()
        async with Client(server) as client:
            for _ in range(2):
                result = await client.call_tool("late", {})
                self.assertEqual(result.structured_content, {"count":"bad"})
        self.assertEqual(cursors, [None, None])
        self.assertEqual(calls, ["late", "late"])

    async def test_guard_invalid_structured_result_rejected(self):
        server, cursors, calls = scenario()
        async with Client(server) as client:
            with self.assertRaisesRegex(RuntimeError, "Invalid structured content"):
                await guarded_call(client, "late", {})
        self.assertEqual(cursors, [None,"next"])
        self.assertEqual(calls, ["late"])

    async def test_guard_valid_result(self):
        server, cursors, calls = scenario(invalid=False)
        async with Client(server) as client:
            result = await guarded_call(client, "late", {})
            self.assertEqual(result.structured_content, {"count":4})
        self.assertEqual(cursors,[None,"next"])
        self.assertEqual(calls,["late"])

    async def test_fail_closed_before_invocation_on_unknown_repeat_duplicate_or_limit(self):
        for kwargs,name,limit,pattern in (
            ({}, "missing", 32, "not present"),
            ({"cycle":True}, "late", 32, "repeated"),
            ({"duplicate":True}, "late", 32, "duplicate"),
            ({}, "late", 1, "page limit"),
        ):
            with self.subTest(pattern=pattern):
                server, _, calls = scenario(**kwargs)
                async with Client(server) as client:
                    with self.assertRaisesRegex(ListingError, pattern):
                        await guarded_call(client, name, {}, max_pages=limit)
                self.assertEqual(calls, [])

    async def test_validation_opt_out_is_not_silently_accepted(self):
        server, cursors, calls = scenario()
        async with Client(server, validate_tool_results=False) as client:
            with self.assertRaisesRegex(ListingError, "validation must be enabled"):
                await guarded_call(client, "late", {})
        self.assertEqual(cursors, [])
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
