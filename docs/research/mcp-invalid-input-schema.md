# MCP invalid input-schema listing blast radius

## Problem

The MCP Python SDK issue [#4149](https://github.com/modelcontextprotocol/python-sdk/issues/4149), opened 2026-12-18 and updated 2026-12-25, reports that one tool with a non-conforming inputSchema can cause client list_tools() validation to reject the entire server listing. Valid sibling tools then become unavailable to the client.

The issue's original reproduction used SDK 2.3.0 and a raw JSON-RPC stdio peer. The latest stable 2.x release at this investigation is [v2.4.1](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.4.1), published 2026-12-21. This experiment pins that release commit, rather than assuming the earlier report still reproduces unchanged.

## Distinction from existing work

- Internal [PR #90](https://github.com/shai-ar/open-research/pull/90) and [PR #83](https://github.com/shai-ar/open-research/pull/83) cover paginated output-schema validation and cursor refresh.
- Internal [PR #38](https://github.com/shai-ar/open-research/pull/38) covers a serial-session caller guard for page-two output validation.
- This probe covers malformed input schemas in a raw server listing, where SDK server-side model construction would prevent creating the malformed payload.

These are adjacent validation boundaries, not the same defect.

## Reproduction

The raw stdio fixture emits three tool-list variants:

1. A valid object schema (positive control).
2. A non-object schema type (type=string) alongside a valid sibling.
3. An object schema whose properties value is a list rather than a mapping, also alongside a valid sibling.

The fixture never invokes a tool. It observes only client discovery and captures the exception type/message. This isolates listing validation from execution authorization or side effects.

Run the exact pinned release workflow:

    python -m unittest discover -s tests -p test_mcp_invalid_input_schema.py -v
    python experiments/mcp_invalid_input_schema.py

The workflow checks out upstream release commit 8472c8a24364fe3015cae5948de5f58904edd708 (tag v2.4.1), verifies the immutable checkout, installs its frozen dependency lock, and runs the fixture with that environment.

## Acceptance criteria

- The valid-only control returns the healthy tool.
- Each malformed-schema case records the actual SDK result without coercing or repairing the schema.
- The result makes clear whether one malformed tool rejects the entire listing or is isolated while valid siblings remain available.
- No malformed tool is invoked.
- The raw response shape, release revision and dependency lock are fixed by the test workflow.

## Security and compatibility tradeoff

Per-tool quarantine can improve availability for clients connected to third-party servers, but it must not silently convert an invalid schema into an executable permissive schema. A safe isolation design would retain a structured diagnostic and exclude the malformed tool from invocation. Whole-list rejection is fail-closed but creates a larger availability blast radius. This repository artifact measures the current release behavior; it does not prescribe or implement an upstream policy.

## Results and limitations

Initial hosted exact-release execution confirmed that the valid-only control passes and both malformed listings fail. The SDK's async task group surfaces an ExceptionGroup containing the Pydantic ValidationError. The first correction updated one assertion but left the second malformed-schema case expecting a bare ValidationError; the second run isolated that remaining test-only mismatch. Both cases now inspect the nested exception chain. A third exact-head run is pending. A local package installation was attempted in an isolated CPU virtual environment but could not resolve the package index because DNS was unavailable; no local runtime result is claimed.

The fixture covers one raw stdio server and two malformed schema shapes. It does not cover network transports, multiple servers, server authentication, dynamic schema mutation, middleware ordering, tool invocation, or any production failure rate. The report is an internal compatibility experiment, not an upstream fix or maintainer-approved proposal.

## Primary references

- [MCP Python SDK #4149](https://github.com/modelcontextprotocol/python-sdk/issues/4149), opened 2026-12-18, updated 2026-12-25.
- [MCP Python SDK v2.4.1 release](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.4.1), published 2026-12-21; release commit 8472c8a24364fe3015cae5948de5f58904edd708.
- [MCP Python SDK #4132](https://github.com/modelcontextprotocol/python-sdk/issues/4132), adjacent but distinct page-two output-schema validation report.
