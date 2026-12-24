# MCP multi-round-trip state-only retry pacing

## Problem and baseline

The MCP Python SDK v2.4.1 multi-round-trip driver can receive an InputRequiredResult with no embedded input requests and only an opaque request_state. Unlike an input-bearing result, this leg has no callback to resolve; the client waits briefly before retrying. An accidental removal or reset error in this delay could turn a state-only server exchange into a tight request loop.

The immutable SDK release commit is [8472c8a24364fe3015cae5948de5f58904edd708](https://github.com/modelcontextprotocol/python-sdk/commit/8472c8a24364fe3015cae5948de5f58904edd708), source path src/mcp/client/_input_required.py. The implementation starts at 50 ms, doubles the delay to a 250 ms cap, and resets the delay when a leg contains input requests. The separate retry-count limit is covered by [PR #86](https://github.com/shai-ar/open-research/pull/86); this artifact isolates pacing and reset behavior.

## Acceptance criteria

1. Six consecutive state-only legs sleep for exactly 50, 100, 200, 250, 250 and 250 ms.
2. The retry receives each opaque request_state unchanged and no input responses on state-only legs.
3. No dispatch callback is invoked for a state-only leg.
4. An input-bearing leg dispatches its request, and the next state-only leg restarts at 50 ms.
5. Tests patch the driver's sleep coroutine, so validation is deterministic and does not rely on wall-clock timing.

## Reproduction

Use CPython 3.13 and the pinned MCP 2.4.1 dependency set:

    python -m pip install "mcp==2.4.1" "mcp-types==2.4.1" "pydantic==2.12.5" "pydantic-core==2.41.5"
    python -m unittest tests.test_mcp_mrtr_state_only_backoff -v

The dedicated GitHub Actions workflow verifies direct package versions and dependency consistency before running the tests.

## Enterprise applicability and limitations

This behavior is relevant to approval, credential and orchestration workflows where a server advances opaque state without requesting user input on every round. The backoff reduces request pressure but is not a wall-clock deadline, global rate limit, circuit breaker, durable checkpoint, or proof of idempotent side effects. The test drives the pure SDK retry function with an in-memory deterministic callback; it does not exercise remote transports, distributed client restarts, or server load.

## Results

Exact code head `137388d89ea10f207212c4406f2539a2aef523cd` passed all required workflows:
- MCP pinned-release runtime [51507779646](https://github.com/shai-ar/open-research/actions/runs/51507779646), job 159181578106: both deterministic tests passed.
- Research [51507779631](https://github.com/shai-ar/open-research/actions/runs/51507779631), job 159181578844: repository unittest discovery, execution-hook tests and ledger recomputation passed.
- Workspace [51507779649](https://github.com/shai-ar/open-research/actions/runs/51507779649), job 159181577492: regression and both workspace synchronization passes passed.

The first dedicated run exposed a test-harness-only AttributeError in the negative dispatch control; replacing the missing test method with a local async assertion callback corrected the harness. The final exact-head run passed. No upstream files are changed.
