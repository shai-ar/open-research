# Deterministic execution-trajectory signals for MCP agents

## Research question

Can a small set of transparent counters identify observable no-progress patterns in tool-using agents without inspecting hidden reasoning, invoking an LLM judge, or treating final task success as the only reliability signal?

This is a distinct follow-up to the semantic-oracle and idempotent-replay mechanism experiment in [PR #71](https://github.com/shai-ar/open-research/pull/71). That experiment measures false commits and duplicate effects under a fixed seeded operation fixture. This artifact measures trace shape: repeated tool calls at an unchanged state version, explicit plan transitions, observation-to-action progress, and action-to-state-change ratio. It does not reimplement or claim the novelty of published trajectory metrics.

## Primary research and prior art

Nath, Kumar, Yadav, Nambi and Chakraborty, [“When Do Agents Go Wrong: A Failure-Centric Evaluation of Agentic Systems”](https://arxiv.org/abs/2612.10794), arXiv:2612.10794v1, submitted 2026-12-07. The preprint proposes execution-trajectory failure categories and reference-free metrics including Tool Usage Entropy, Plan Distribution Divergence and Reasoning-Action Correlation. Its GAIA and WebVoyager results are author-reported; they are not reproduced here. This implementation deliberately uses simpler counters over explicit public trace fields and does not infer reasoning/action correlation or hidden model state.

## Metric definitions

- **Repeated-tool rate after unchanged state:** repeated occurrences of the same (tool, state_version) pair after its first occurrence, divided by total tool calls.
- **Plan-change count:** transitions between consecutive explicit plan_id values on tool-call events. This is a count, not a plan-quality score.
- **Observation-to-action progress:** fraction of observations followed by at least one tool call before the next observation (or end of trace).
- **Actions per state change:** total tool calls divided by explicit monotonic state-change events; null when no state change is recorded.

Only tool_call, observation and state_change events are consumed. Observation annotations such as schema_valid and semantic_ok are intentionally ignored by the metric function. The schema-valid semantic-error fixture demonstrates that trace-shape signals cannot establish semantic correctness without an independent oracle.

## Reproduction

Python 3.11+, standard library only:

```sh
python3 -m unittest discover -s tests -p test_mcp_trajectory_signals.py -v
python3 -m experiments.mcp_stateless.trajectory_signals
```

The command emits three deterministic fixtures: a repeated no-progress loop, a successful recovery with a plan transition and explicit state change, and a schema-valid but semantically incorrect observation. Unit tests assert exact expected counters, reject malformed/non-monotonic state transitions, and verify that changing semantic annotations does not change the trace-shape metrics.

## Acceptance criteria

- The no-progress fixture records two repeated calls out of three at state version zero.
- The recovery fixture records one plan transition, one state change and two observations followed by an action.
- A schema-valid semantic error remains indistinguishable from a correct observation to these shape metrics.
- Missing state changes produce a null actions-per-state-change value, not infinity or a fabricated zero denominator.
- Unknown event types and boolean-as-integer state versions are rejected.

## Applicability and limitations

For financial services, repeated payment or account tools against an unchanged ledger version can be surfaced for review before a side effect is committed. For logistics, a dispatch agent repeatedly querying the same shipment state can be identified as a no-progress trace. These are observability signals only: they do not authorize or block actions, prove that a state version is trustworthy, detect semantically wrong results, establish causality, or replace transactional idempotency.

The fixtures are synthetic and deterministic. No live MCP server, model, external service, production trace, confidential data, latency benchmark or upstream repository is used. The counters have no statistical validation and should not be compared numerically with the paper's metrics. Their purpose is to make a small, auditable set of trajectory observables reproducible before integrating them with real evaluation traces.
