"""Emit deterministic evidence for the pinned MCP JSON-depth boundary."""

import json

import pydantic_core
from mcp.server._malformed import recover_request_id

from tests.test_mcp_json_depth_contract import request_with_depth


def observe(depth: int) -> dict[str, object]:
    raw = request_with_depth(depth)
    try:
        pydantic_core.from_json(raw)
    except ValueError:
        accepted = False
    else:
        accepted = True
    return {
        "depth": depth,
        "parser_accepted": accepted,
        "recoverable_request_id": recover_request_id(raw),
    }


def main() -> None:
    print(json.dumps({
        "sdk": "mcp==2.4.1",
        "parser": "pydantic_core.from_json",
        "observations": [observe(8), observe(512), observe(1500)],
    }, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
