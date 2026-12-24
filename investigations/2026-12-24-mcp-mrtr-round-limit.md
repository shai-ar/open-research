# MCP multi-round-trip retry bound

## Problem

The 2026-07-28 MCP protocol replaces server-initiated callbacks with InputRequiredResult responses. A client resolves embedded requests and retries the original operation with input_responses and opaque request_state. A retry loop without a strict count bound can turn a valid-but-never-completing server exchange into repeated work and resource consumption.

## Baseline and source contract

The pinned MCP Python SDK v2.4.1 implementation at src/mcp/client/_input_required.py defines a default maximum of 10 retry rounds. The driver increments the round counter before dispatch and raises InputRequiredRoundsExceededError when the next pending result would exceed the configured limit. The high-level client exposes input_required_max_rounds.

Primary sources:
- [MCP Python SDK v2.4.1 release](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.4.1), published 2026-12-21; immutable release commit 8472c8a24364fe3015cae5948de5f58904edd708.
- [Multi-round-trip requests guide](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/handlers/multi-round-trip.md), current maintainer documentation; describes the retry protocol and ten-round cap.
- [2026-07-28 MCP specification](https://modelcontextprotocol.io/specification/2026-07-28), protocol definition for embedded input requests and response handling.

## Experiment

A real in-memory SDK client talks to a deterministic low-level server that returns another InputRequiredResult on every invocation. The test configures a two-round limit, accepts each embedded elicitation, and records the request state passed to every server invocation.

Acceptance criteria:
1. The initial call plus exactly two retries reach the server.
2. Exactly two callbacks run; the third pending result raises InputRequiredRoundsExceededError before another callback or retry.
3. Opaque request state is echoed byte-for-byte across retry legs.
4. The original tool name and arguments remain unchanged.
5. The SDK default remains ten rounds.

Reproduce with CPython 3.13 and the pinned MCP 2.4.1 dependency set:

    python -m pip install "mcp==2.4.1" "mcp-types==2.4.1" "pydantic==2.12.5" "pydantic-core==2.41.5"
    python -m unittest tests.test_mcp_mrtr_round_limit -v

The GitHub workflow verifies package versions in a clean hosted environment before running the tests.

## Enterprise applicability and limitations

The cap bounds repeated approval, credential, or client-context round trips in enterprise agent workflows. It is a count bound, not a wall-clock deadline, rate limit, or proof of idempotent external side effects. A client that owns the loop manually must add its own deadline, persistence, retry policy and audit trail. The test uses an in-memory server and synthetic responses; it does not exercise remote transports, multi-process request-state sealing, authentication, or real user approvals.

## Results

Pending exact-head CI. No upstream SDK changes are made or implied.
