# MCP bounded JSON decoding: dependency-boundary experiment

## Engineering question

The MCP Python SDK 2.4.1 release notes state that the 2026-07-28 Streamable
HTTP request path now uses `pydantic_core.from_json()` rather than
`json.loads()`, rejecting overly nested JSON before Pydantic message
validation. This changes a parser boundary, not the JSON-RPC schema contract.
The relevant implementation is
[`streamable_http.py` at SDK commit `8472c8a`](https://github.com/modelcontextprotocol/python-sdk/blob/8472c8a/src/mcp/server/streamable_http.py).

The SDK release lock pins `pydantic-core==2.41.5`. The experiment must therefore
be run against that exact dependency before making a release-specific
compatibility claim.

## Baseline and acceptance criteria

- Baseline: Python standard-library `json.loads`.
- Candidate: `pydantic_core.from_json`.
- Input: syntactically valid, recursively nested JSON arrays with a single
  scalar leaf; sweep the boundary rather than assuming a documented limit.
- Record parser version, Python version, input depth, byte length, acceptance
  or rejection, and exception class/message.
- Acceptance for a pinned SDK result: run under the SDK 2.4.1 lock
  (`pydantic-core==2.41.5`), reproduce the same result twice, and retain the
  raw JSON output. Also test malformed JSON and JSON-RPC request-ID recovery
  through the actual ASGI transport before claiming transport-level behavior.

## Reproduction

From the repository root:

```bash
python3 -m unittest discover -s tests -p 'test_mcp_bounded_json_depth.py' -v
python3 experiments/mcp_bounded_json_depth.py --depths 190 199 200 201 250 300
python3 -m pip install 'pydantic-core==2.41.5'
python3 experiments/mcp_bounded_json_depth.py --depths 190 199 200 201 250 300
```

The first two commands need only the Python standard library. The third-party
parser is optional; when absent, the harness reports only the baseline.

## Current local observation (not the SDK lock environment)

On the available CPython 3.13 environment with pydantic-core 2.46.5, the
standard-library parser accepted nested arrays at depths 250 through 2,000,
while pydantic-core rejected depth 201 and above with
`ValueError: recursion limit exceeded`. Depth 200 was accepted by both.
This is a local observation on 2.46.5, not a result for the SDK's locked 2.41.5
or for the SDK's complete ASGI request path.

## Limitations and enterprise relevance

The harness isolates parser behavior. It does not measure HTTP body-size limits,
request timeouts, memory amplification, schema-validation cost, or request-ID
recovery. A parser recursion bound is not a byte-size bound. Financial-services
and public-sector MCP gateways should separately enforce transport body-size
and timeout limits, then verify that parse failures map to bounded protocol
errors without losing recoverable request correlation.

## Primary references

- [MCP Python SDK v2.4.1 release, 2026-12-21](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.4.1):
  release notes describe bounded JSON decoding and request-ID recovery.
- [SDK implementation at signed commit `8472c8a`](https://github.com/modelcontextprotocol/python-sdk/blob/8472c8a/src/mcp/server/streamable_http.py):
  calls `pydantic_core.from_json(body)` and recovers request IDs on parse
  errors.
- [SDK lockfile at the same commit](https://github.com/modelcontextprotocol/python-sdk/blob/8472c8a/uv.lock):
  pins pydantic-core 2.41.5.

No upstream repository is modified by this experiment.
