"""Exercise MCP 2026-07-28 parse-error ID recovery through the real ASGI handler.

The fixture places a syntactically valid but deeply nested value inside params.
pydantic-core rejects the request at its recursion boundary; the SDK's recovery
path uses the stdlib decoder to preserve the otherwise valid JSON-RPC request ID.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp.server import Server
from mcp.types import ListToolsResult
from mcp.server._streamable_http_modern import handle_modern_request
from mcp.shared.inbound import MCP_PROTOCOL_VERSION_HEADER
from mcp_types import PARSE_ERROR
from mcp_types.version import LATEST_MODERN_VERSION


def payload(depth: int, request_id: str | int) -> bytes:
    value: Any = 0
    for _ in range(depth):
        value = [value]
    return json.dumps({
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/list",
        "params": {
            "_meta": {
                "io.modelcontextprotocol/protocolVersion": LATEST_MODERN_VERSION,
                "io.modelcontextprotocol/clientCapabilities": {},
            },
            "nested": value,
        },
    }).encode("utf-8")


async def on_list_tools(ctx: Any, params: Any) -> ListToolsResult:
    """Return a valid empty listing so the positive control reaches success."""
    return ListToolsResult(tools=[])


async def post(server: Server[Any], body: bytes) -> tuple[int, dict[str, Any]]:
    sent: list[dict[str, Any]] = []
    delivered = False

    async def receive() -> dict[str, Any]:
        nonlocal delivered
        if not delivered:
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/mcp",
        "raw_path": b"/mcp",
        "query_string": b"",
        "root_path": "",
        "headers": [
            (b"host", b"127.0.0.1"),
            (b"content-type", b"application/json"),
            (b"accept", b"application/json"),
            (b"mcp-method", b"tools/list"),
            (MCP_PROTOCOL_VERSION_HEADER.lower().encode(), LATEST_MODERN_VERSION.encode()),
        ],
        "client": ("127.0.0.1", 12345),
        "server": ("127.0.0.1", 8000),
    }
    async with server.lifespan(server) as lifespan_state:
        await handle_modern_request(server, None, True, lifespan_state, scope, receive, send)

    start = next(message for message in sent if message["type"] == "http.response.start")
    chunks = [message.get("body", b"") for message in sent if message["type"] == "http.response.body"]
    response_body = b"".join(chunks)
    return start["status"], json.loads(response_body) if response_body else {}


async def main() -> None:
    server: Server[Any] = Server("parse-error-recovery", on_list_tools=on_list_tools)
    shallow_id = "depth-200-control"
    status, response = await post(server, payload(198, shallow_id))
    assert status == 200, (status, response)
    assert response.get("id") == shallow_id, (status, response)
    assert "error" not in response, (status, response)
    assert isinstance(response.get("result"), dict), (status, response)
    assert isinstance(response["result"].get("tools"), list), (status, response)

    deep_id = "depth-201-recovery"
    status, response = await post(server, payload(199, deep_id))
    assert status == 400, (status, response)
    assert response.get("id") == deep_id, response
    assert response.get("error", {}).get("code") == PARSE_ERROR, response

    numeric_id = 17
    status, numeric_response = await post(server, payload(199, numeric_id))
    assert status == 400, (status, numeric_response)
    assert numeric_response.get("id") == numeric_id, numeric_response
    assert numeric_response.get("error", {}).get("code") == PARSE_ERROR, numeric_response

    print(json.dumps({
        "sdk": "mcp==2.4.1",
        "protocol": LATEST_MODERN_VERSION,
        "positive_control": {"depth": 198, "status": "accepted", "request_id": shallow_id},
        "parse_error": {
            "depth": 199,
            "http_status": status,
            "code": PARSE_ERROR,
            "recovered_request_ids": [response["id"], numeric_response["id"]],
        },
    }, sort_keys=True))


if __name__ == "__main__":
    asyncio.run(main())
