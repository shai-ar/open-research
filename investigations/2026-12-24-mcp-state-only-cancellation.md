# MCP state-only retry cancellation boundary

## Problem and baseline

The MCP Python SDK v2.4.1 multi-round-trip driver waits with `anyio.sleep()` before retrying an `InputRequiredResult` that contains opaque request state but no input requests. The existing state-only pacing experiment verifies the delay sequence; a separate termination property is that cancellation while waiting must stop the client before it sends another request.

The immutable release source is [commit 8472c8a24364fe3015cae5948de5f58904edd708](https://github.com/modelcontextprotocol/python-sdk/commit/8472c8a24364fe3015cae5948de5f58904edd708), path `src/mcp/client/_input_required.py`. The driver awaits its backoff before invoking the retry callback. This experiment pins that ordering under cooperative cancellation.

## Acceptance criteria

1. A deterministic state-only first result enters the 50 ms backoff.
2. The test cancels the enclosing AnyIO cancel scope while the backoff is suspended.
3. Cancellation propagates out of the wait and the retry callback is never invoked.
4. The test records exactly one attempted sleep and zero retries.
5. The test uses an in-memory callback and a pinned release; it does not depend on elapsed wall-clock timing.

## Reproduction

Use CPython 3.13:

```sh
python -m pip install "mcp==2.4.1" "mcp-types==2.4.1" "pydantic==2.12.5" "pydantic-core==2.41.5"
python -m unittest tests.test_mcp_mrtr_state_only_cancellation -v
```

The dedicated workflow verifies direct package versions and dependency consistency before running the test.

## Enterprise applicability and limitations

Approval, credential and orchestration clients often need to cancel a pending operation during shutdown, user abandonment or request-budget exhaustion. This contract checks that cancellation does not trigger an additional server request after the wait. It does not prove transport-level cancellation delivery, server-side cancellation, rollback of already committed effects, a global deadline, or idempotent retry semantics. The test covers one cancellation point in the pure SDK driver only.

## Primary source

- Model Context Protocol Python SDK v2.4.1, immutable commit `8472c8a24364fe3015cae5948de5f58904edd708`, `src/mcp/client/_input_required.py`; release published 2026-12-21.
- Related internal pacing boundary: [PR #87](https://github.com/shai-ar/open-research/pull/87). This test is intentionally limited to cancellation ordering, not another backoff measurement.
