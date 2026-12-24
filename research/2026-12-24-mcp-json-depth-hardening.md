# MCP JSON depth hardening: parser and request-correlation boundary

**Status:** reproducible proposal; exact-head hosted validation required.

## Engineering question

Does the MCP Python SDK's modern Streamable HTTP parser reject deeply nested JSON before model validation, while retaining a valid JSON-RPC request identifier when the malformed body is still inspectable?

This is a bounded parser/resource-exhaustion contract. It is separate from MCP wire conformance, tool-schema enforcement, authorization, and application idempotency.

## Primary source

The MCP Python SDK **v2.4.1**, signed release commit [8472c8a24364fe3015cae5948de5f58904edd708](https://github.com/modelcontextprotocol/python-sdk/commit/8472c8a24364fe3015cae5948de5f58904edd708), was released on **2026-12-21**. Its release notes describe bounded JSON decoding for the 2026-07-28 Streamable HTTP path. In the released source, `src/mcp/server/streamable_http.py` and `src/mcp/server/_streamable_http_modern.py` use `pydantic_core.from_json`; malformed-body response handling delegates request correlation to `recover_request_id` in `src/mcp/server/_malformed.py`.

The recovery helper deliberately uses the standard-library JSON decoder as a separate best-effort step. Consequently, a body can exceed the transport parser's nesting limit yet remain shallow enough for the recovery parser to extract its request ID. At more extreme nesting, recovery can fail closed and return no ID.

## Reproduction

Python 3.12; install the exact runtime:

```sh
python -m pip install "mcp==2.4.1" "pydantic-core==2.41.5"
python -m unittest tests.test_mcp_json_depth_contract -v
python -m experiments.mcp_json_depth_contract
```

The test uses synthetic JSON-RPC requests only. It checks a shallow accepted control, a 512-level request rejected by the bounded parser while preserving request ID 7, and a 1,500-level request rejected with no recoverable ID. The expected parser behavior is verified by the pinned runtime rather than inferred from the source note.

## Acceptance criteria

- The shallow request parses and retains its identifier.
- The 512-level request raises the parser's bounded-depth `ValueError` while the independent recovery parser returns identifier 7.
- The 1,500-level request is rejected and identifier recovery returns `None`.
- Exact-head CI records the installed package versions and all three assertions.
- The evidence remains scoped to the released parser and helper; no HTTP endpoint or full MCP conformance result is inferred.

## Enterprise relevance and tradeoffs

Gateways processing untrusted agent requests benefit from a parser-level nesting limit before Pydantic model construction. Correlating a parse error to an otherwise recoverable request ID improves diagnostics without accepting the body. Extremely malformed bodies may not carry a recoverable identifier; callers must handle an uncorrelated parse error.

This experiment does not measure CPU/memory consumption, request-size limits, HTTP status/body behavior, denial-of-service resistance under concurrency, or production gateway behavior. It does not reproduce an exploit or propose an upstream change. The upstream SDK's implementation and release remain the authority for the behavior under test.

## Prior-art and overlap

- The official [MCP conformance framework](https://github.com/modelcontextprotocol/conformance) verifies protocol-level wire behavior; this local contract focuses on the released Python parser's nesting and error-correlation boundary.
- Repository PR #67 covers stateless transport and multi-worker routing.
- PR #83 covers pagination schema validation.
- PR #94 documents conformance evidence boundaries.
- This test does not duplicate those scopes and does not claim a conformance pass.
