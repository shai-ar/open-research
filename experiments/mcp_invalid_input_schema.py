"""Raw stdio probe for MCP client handling of malformed tool input schemas."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

VALID_TOOL = {
    "name": "healthy",
    "description": "A valid sibling tool",
    "inputSchema": {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
    },
}
INVALID_TYPE_TOOL = {
    "name": "invalid_type",
    "description": "Non-object input schema",
    "inputSchema": {"type": "string"},
}
INVALID_PROPERTIES_TOOL = {
    "name": "invalid_properties",
    "description": "Non-mapping properties",
    "inputSchema": {"type": "object", "properties": ["query"]},
}


def _write_server(directory: Path, tools: list[dict[str, Any]]) -> Path:
    server = directory / "raw_server.py"
    payload = json.dumps(tools)
    server.write_text(
        "import json, sys\n"
        f"TOOLS = json.loads({payload!r})\n"
        "for line in sys.stdin:\n"
        "    request = json.loads(line)\n"
        "    if 'id' not in request:\n"
        "        continue\n"
        "    method = request.get('method')\n"
        "    params = request.get('params') or {}\n"
        "    if method == 'initialize':\n"
        "        result = {'protocolVersion': params.get('protocolVersion'), 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'raw-schema-fixture', 'version': '1.0.0'}}\n"
        "    elif method == 'tools/list':\n"
        "        result = {'tools': TOOLS}\n"
        "    else:\n"
        "        print(json.dumps({'jsonrpc': '2.0', 'id': request['id'], 'error': {'code': -32601, 'message': 'method not found'}}), flush=True)\n"
        "        continue\n"
        "    print(json.dumps({'jsonrpc': '2.0', 'id': request['id'], 'result': result}), flush=True)\n",
        encoding="utf-8",
    )
    return server


def _exception_chain(exc: BaseException) -> list[dict[str, str]]:
    if isinstance(exc, BaseExceptionGroup):
        return [item for child in exc.exceptions for item in _exception_chain(child)]
    return [{"type": type(exc).__name__, "message": str(exc)}]


async def probe(tools: list[dict[str, Any]]) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="mcp-input-schema-") as tmp:
        server = _write_server(Path(tmp), tools)
        from mcp import Client
        from mcp.client.stdio import StdioServerParameters

        parameters = StdioServerParameters(command=sys.executable, args=[str(server)])
        try:
            async with Client(parameters) as client:
                result = await client.list_tools()
        except Exception as exc:
            return {
                "outcome": "listing_rejected",
                "exception_type": type(exc).__name__,
                "exception_chain": _exception_chain(exc),
                "message": str(exc),
                "returned_tools": [],
            }
        return {
            "outcome": "listing_returned",
            "exception_type": None,
            "message": None,
            "returned_tools": [tool.name for tool in result.tools],
        }


async def main() -> dict[str, Any]:
    return {
        "valid_control": await probe([VALID_TOOL]),
        "invalid_type_with_valid_sibling": await probe([INVALID_TYPE_TOOL, VALID_TOOL]),
        "invalid_properties_with_valid_sibling": await probe([INVALID_PROPERTIES_TOOL, VALID_TOOL]),
    }


if __name__ == "__main__":
    import anyio
    print(json.dumps(anyio.run(main), indent=2, sort_keys=True))
