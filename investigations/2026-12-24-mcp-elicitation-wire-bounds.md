# MCP v2.4.1 elicitation list bounds: superset versus wire models

## Question

The official Python SDK v2.4.1 release notes (2026-12-21) state that multi-select `ElicitResult.content` lists are bounded to 1,000 items at the wire-input layer. The immutable release source defines a 1,000-item maximum on the version-superset `mcp_types.ElicitResult`, while the generated revision-specific classes `mcp_types._v2025_11_25.ElicitResult` and `mcp_types._v2026_07_28.ElicitResult` expose list fields without that constraint.

This experiment compares those model validators directly. It does not assume which model the transport dispatch path selects.

## Reproduction

The hosted workflow installs `mcp==2.4.1`, `mcp-types==2.4.1`, `pydantic==2.12.5` and `pydantic-core==2.41.5`, checks versions, then runs:

```bash
python experiments/mcp_elicitation_wire_bounds.py
python -m unittest tests.test_mcp_elicitation_wire_bounds -v
```

The payload is a harmless `elicitation/create` result with one `content.choices` string array. Counts 999, 1,000 and 1,001 bracket the published bound.

## Acceptance criteria

- All three model variants accept 1,000 values.
- The version-superset model rejects 1,001.
- The two revision-specific wire models are measured independently; their behavior must not be inferred from the superset class.
- Invalid count inputs are rejected by the harness.

## Interpretation and limitations

A difference between model validators is a compatibility boundary worth tracing, not proof of a protocol vulnerability or transport bypass. The next acceptance step is to trace the release's actual negotiated-version request/response decoding and demonstrate which model validates a received elicitation result for each supported protocol revision. No network service, user data or external action is involved.

For enterprise workflows such as multi-select approvals or logistics exception forms, an enforced item cap can bound validation and downstream processing cost. The cap also limits legitimate bulk selections, so callers should paginate or split large workflows rather than silently truncate user input.

## Primary source

- Model Context Protocol Python SDK, [v2.4.1 release](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.4.1), published 2026-12-21; release commit `8472c8a24364fe3015cae5948de5f58904edd708`.
- Immutable source: `src/mcp-types/mcp_types/_types.py`, `_v2025_11_25/__init__.py`, and `_v2026_07_28/__init__.py` at that commit.

The artifact is an internal source-boundary comparison only. It is not an upstream fix or a claim that the transport path is unbounded.
