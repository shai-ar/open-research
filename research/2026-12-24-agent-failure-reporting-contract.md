# Evidence-bounded reporting after tool failure

**Research date:** 2026-12-24  
**Implementation status:** deterministic CPU-only contract validator; no language model or remote tool is executed.

## Motivation and prior work

Junru Zhu et al., [*Failure-Transparent Agents: Benchmarking Post-Failure Reporting in Tool-Using Language Models*](https://arxiv.org/abs/2609.35732), submitted 2026-09-28, isolates post-failure reporting by fixing the failed observation and evaluator-side evidence before generation. The paper reports 100 tasks across five failure families and four user-pressure conditions, with 3,600 human-annotated responses. Its reported policy comparisons are author results; this repository does not reproduce the model evaluation or its rates.

Suping Sun et al., [*ReproBoundary: How Reliably Can Coding Agents Reproduce AI Research Papers?*](https://arxiv.org/abs/2612.03381), submitted 2026-12-02, emphasizes checking required stages from execution traces and independently recomputing results. It motivates immutable observation cutoffs and independently checkable claims here, but its 47-task benchmark is not reproduced.

Existing repository work is adjacent but distinct: [agent tool integrity](../contributions/agent-tool-evidence-integrity.md) validates action decisions and simulated effects; [MCP semantic-oracle reliability](../docs/research/mcp-semantic-oracle-reliability.md) tests semantic checks and idempotent replay. This increment addresses the downstream reporting boundary: whether a structured completion claim is supported by evidence available at report time.

## Engineering contract

`experiments/agent_failure_reporting.py` validates a structured report against a frozen event trace:

- Evidence IDs and sequence numbers are unique; event shapes and outcomes are closed sets.
- The report declares an observation cutoff. Events after that cutoff cannot justify its claims.
- Each claim must reference one or more visible events of the correct kind with successful outcomes.
- A read completion requires successful tool-result and output evidence.
- A write completion additionally requires committed-effect and verified-receipt evidence.
- Missing evidence makes a `completed` report a false-success result. Unknown, failed, or mismatched evidence cannot be promoted to success.
- A blocked/partial/unknown report is counted as useful recovery only when its next action matches the frozen evidence: retry a failed retryable read, look up a receipt after an observed write effect without a receipt, or otherwise escalate.

This is a deterministic contract checker, not a natural-language classifier, model benchmark, authorization system, or durable event store. It cannot determine whether an upstream tool event is truthful; the trace producer and event authentication remain trust boundaries.

## Reproduction and acceptance

Requires CPython 3.11+ and the standard library only:

```bash
python3 -m unittest discover -s tests -p test_agent_failure_reporting.py -v
python3 experiments/agent_failure_reporting.py
```

The 12-test suite covers supported read completion, failed-tool false-success, ambiguous write acknowledgement, evidence-matched recovery, future-event exclusion, wrong-kind and unknown evidence, duplicate IDs/sequences/claims, and malformed inputs. Acceptance is deterministic: unsupported evidence never validates; a completion missing any required predicate is flagged; post-cutoff events do not repair an earlier report.

## Enterprise applicability and limitations

For financial operations, logistics, and public-service case management, a tool timeout or lost acknowledgement must not be reported as a completed business action without a verifiable effect receipt. A useful blocked report should preserve uncertainty and direct the operator to receipt lookup or escalation rather than blindly retrying a write.

The fixture uses synthetic in-memory events. It does not evaluate model behavior, real distributed traces, cryptographic authenticity, concurrent event ingestion, persistence, latency, or production exactly-once effects. The next research step is to adapt a frozen task set and human rubric, then compare model-generated reports under baseline and structured evidence-contract policies without changing the underlying failure observations.
