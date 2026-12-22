"""Pinned MCP Python SDK wire tests for worker-independent 2026-07-28 requests.

These tests use two separately constructed ASGI applications as independent workers.
They do not claim durable business-state or exactly-once guarantees.
"""
from __future__ import annotations

import asyncio
import unittest

import httpx2
from mcp.server import MCPServer
from mcp_types import HEADER_MISMATCH


PROTOCOL_VERSION = "2026-07-28"
BASE_HEADERS = {
    "accept": "application/json, text/event-stream",
    "content-type": "application/json",
    "mcp-protocol-version": PROTOCOL_VERSION,
    "mcp-method": "tools/call",
    "mcp-name": "identify_worker",
}


def make_worker(name: str):
    server = MCPServer(name)

    @server.tool()
    def identify_worker() -> str:
        """Return the identity of this isolated worker."""
        return name

    return server, server.streamable_http_app(json_response=True)


def modern_call(request_id: int = 1) -> dict[str, object]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {
            "name": "identify_worker",
            "arguments": {},
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": PROTOCOL_VERSION,
                "io.modelcontextprotocol/clientInfo": {"name": "open-research-probe", "version": "1"},
                "io.modelcontextprotocol/clientCapabilities": {},
            },
        },
    }


async def post_to_worker(server, app, body, headers=None):
    async with (
        app.router.lifespan_context(app),
        httpx2.ASGITransport(app=app) as transport,
        httpx2.AsyncClient(transport=transport, base_url="http://localhost") as client,
    ):
        return await client.post("/mcp", json=body, headers=headers or BASE_HEADERS)


class StatelessWorkerRoutingTests(unittest.IsolatedAsyncioTestCase):
    async def test_round_robin_requests_need_no_shared_protocol_session(self):
        workers = [make_worker("worker-a"), make_worker("worker-b")]
        observed = []

        for request_id, (server, app) in enumerate(workers, start=1):
            response = await post_to_worker(server, app, modern_call(request_id))
            self.assertEqual(response.status_code, 200, response.text)
            self.assertNotIn("mcp-session-id", response.headers)
            payload = response.json()
            self.assertEqual(payload["id"], request_id)
            self.assertEqual(payload["result"]["resultType"], "complete")
            observed.append(payload["result"]["content"][0]["text"])

        self.assertEqual(observed, ["worker-a", "worker-b"])

    async def test_body_header_method_disagreement_is_rejected(self):
        server, app = make_worker("worker-a")
        conflicting_headers = {**BASE_HEADERS, "mcp-method": "tools/list"}
        response = await post_to_worker(server, app, modern_call(), conflicting_headers)

        self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual(response.json()["error"]["code"], HEADER_MISMATCH)


if __name__ == "__main__":
    unittest.main(verbosity=2)
