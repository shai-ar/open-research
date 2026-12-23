# MCP semantic verification and idempotent commit: deterministic CPU experiment

## Question

How do semantic verification, typed recovery feedback, and an idempotent operation identifier affect false commits and recovery when a tool response is syntactically valid but may be semantically wrong?

This complements [PR #67](https://github.com/shai-ar/open-research/pull/67), which tests stateless transport routing, and [PR #68](https://github.com/shai-ar/open-research/pull/68), which tests principal-bound application handles.

## Design

A standard-library simulator uses seed 20261222 and 100 synthetic operations. Every result is schema-valid; 20% of first results are deliberately wrong. Four arms use identical scenarios: no oracle; oracle plus blind retry; oracle plus typed feedback; and oracle plus lost acknowledgement followed by replay of the same operation ID. A fifth negative control disables the oracle and must fail closed.

## Reproduction

Python 3.11+, standard library only:

```sh
python3 -m unittest discover -s tests -p test_mcp_oracle_reliability.py -v
python3 -m experiments.mcp_stateless.oracle_reliability
```

The experiment emits deterministic per-trial JSONL followed by per-arm summary records. No network, model weights, credentials, or external side effects are used.

## Acceptance criteria

- All 400 primary-arm responses are schema-valid.
- The no-oracle arm exposes 20 false commits.
- Oracle-gated blind retry has zero false commits but completes only 80 operations.
- Typed feedback completes all 100 synthetic operations without false commits.
- Lost-ack replay produces zero duplicate side effects in the operation-ID fixture.
- An unavailable oracle authorizes no commit.

## Interpretation and limitations

This is a deterministic mechanism test, not an LLM or MCP wire-level benchmark. The correction after typed feedback is scripted; it does not measure model ability to understand feedback. The oracle is an exact fixture comparison and may not exist for subjective enterprise tasks. The in-memory operation map does not prove durable crash recovery, concurrent database transactions, distributed exactly-once execution, or external API behavior. No latency, token, throughput, or cost claims are made.

For financial operations, the transferable question is whether a deterministic domain control can authorize a side effect independently of model output. For logistics, it is whether replaying an operation identifier prevents duplicate shipment commands. Both require domain-specific transactional and audit controls beyond this experiment.

## Prior art

Narayan, Wajid and Agrawala, *Reliability Must Be A Protocol-Level Requirement of the Agentic Web*, arXiv:2612.16953v1 (2026-12-10), report an execution-oracle ablation in which an MCP baseline with a deterministic oracle and retry also avoids false commits. This experiment claims no novelty for oracle gating; it provides a reproducible control over typed feedback and lost-ack idempotent replay. The preprint is author-reported and is not independently reproduced here: https://arxiv.org/abs/2612.16953.

The MCP 2026-07-28 revision removes protocol-level Streamable HTTP sessions; applications needing cross-call state must model it explicitly: https://modelcontextprotocol.io/specification/2026-07-28.
