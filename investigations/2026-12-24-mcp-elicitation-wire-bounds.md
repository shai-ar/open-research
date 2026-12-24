# MCP v2.4.1 elicitation list bounds: superset versus wire models

## Question

The official Python SDK v2.4.1 release notes (2026-12-21) state that multi-select `ElicitResult.content` lists are bounded to 1,000 items at wire validation. The immutable release source defines a 1,000-item maximum on the version-superset `mcp_types.ElicitResult`, while the generated revision-specific classes `mcp_types._v2025_11_25.ElicitResult` and `mcp_types._v2026_07_28.ElicitResult` expose list fields without that constraint.

This experiment compares those model validators directly. It does not assume which model the transport dispatch path selects.

## Reproduction

The dedicated workflow uses CPython 3.13.18 and directly pins `mcp==2.4.1`, `mcp-types==2.4.1`, `pydantic==2.12.5`, and `pydantic-core==2.41.5`; it checks the installed versions before running:

```bash
python experiments/mcp_elicitation_wire_bounds.py
python -m unittest tests.test_mcp_elicitation_wire_bounds -v
```

The payload is a harmless `elicitation/create` result with one `content.choices` string array. Counts 999, 1,000 and 1,001 bracket the published bound.

## Results

**Exact-head checks passed**

At exact head `ed6bf4976814fae0a64b00cc0d4662d1222c6986`:

- MCP release runtime [51470915548](https://github.com/shai-ar/open-research/actions/runs/51470915548) passed. The 999- and 1,000-item payloads were accepted by all three validators. At 1,001, the version-superset validator rejected with `ValidationError`, while both revision-specific wire validators accepted.
- Four dedicated unit tests passed, including below-limit, exact-limit, over-limit, and invalid harness-input controls.
- Research [51470915523](https://github.com/shai-ar/open-research/actions/runs/51470915523) passed full repository unittest discovery, execution-hook tests and ledger recomputation.
- Workspace [51470915556](https://github.com/shai-ar/open-research/actions/runs/51470915556) passed regression and both synchronization passes.

The runtime workflow pins the four direct packages above; transitive dependencies are resolved by pip rather than locked as a complete hash-checked environment.

## Interpretation and limitations

A model-level difference is not proof of a protocol vulnerability or transport bypass. The immutable release source trace narrows the interpretation: `ServerSession.elicit_form()` passes the version-superset `types.ElicitResult` to `send_request()` (`src/mcp/server/session.py`, lines 405–414); `send_request()` calls `result_type.model_validate(result)` after `validate_client_result()` (`lines 108–143`). Therefore the high-level typed server elicitation path applies the 1,000-item superset bound after the protocol-version result check. The generated revision-specific classes accept 1,001 only when validated directly in isolation; that does not demonstrate acceptance by `ServerSession.elicit_form()`. A direct low-level/custom dispatcher path was not exercised, so no universal claim is made about every embedding. No network service, user data or external action is involved.

For enterprise workflows such as multi-select approvals or logistics exception forms, an enforced item cap can bound validation and downstream processing cost. The cap also limits legitimate bulk selections, so callers should paginate or split large workflows rather than silently truncate user input.

## Primary source

- Model Context Protocol Python SDK, [v2.4.1 release](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.4.1), published 2026-12-21; release commit `8472c8a24364fe3015cae5948de5f58904edd708`.
- Immutable source: `src/mcp-types/mcp_types/_types.py`, `_v2025_11_25/__init__.py`, and `_v2026_07_28/__init__.py` at that commit.

The artifact is an internal source-boundary comparison only. It is not an upstream fix or a claim that the transport path is unbounded.


## Modern 2026-07-28 multi-round-trip path — added 2026-12-24

The SDK's current [multi-round-trip guide](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/handlers/multi-round-trip.md) describes a distinct path: a server returns InputRequiredResult with an ElicitRequest; the client answers through elicitation_callback, then retries tools/call with input_responses and request_state. This is not the legacy elicitation/create back-channel exercised above.

A second in-memory regression now uses Client(server) and a low-level Server to negotiate 2026-07-28, return an elicitation request, and answer it with 1,001 choices. It asserts the modern protocol version and checks whether the server receives all 1,001 choices on the retry. This isolates modern wire/result parsing from the legacy ServerSession.elicit_form() validator.

The test is committed at exact code head 64c7974bcee3e605362bd94453c6a26c659af640. Hosted MCP runtime, Research and Workspace checks have not yet appeared for this head at the time of this documentation update; no result is claimed. If it passes, the result establishes acceptance on this particular in-memory modern SDK path only. It does not imply acceptance by legacy typed server helpers, alternate transports, custom dispatchers, or arbitrary embeddings.

The distinction matters for enterprise workflows that use multi-round-trip approval forms: protocol-era selection changes which typed result boundary is exercised. Applications should still enforce domain-specific cardinality and authorization limits before processing large selections.
