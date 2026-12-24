# Protocol-level reliability claims in MCP agents: evidence review

**Reviewed:** 2026-12-24  
**Status:** source review and experiment specification; no reproduction is claimed.

## Engineering question

Where should an agent system detect a semantically invalid tool result: in the transport/client, in a session or task contract, or in an application-level effect oracle? The distinction matters in enterprise workflows because a syntactically valid response can still be stale, incomplete, inconsistent with the requested operation, or impossible to commit safely.

This review compares three recent research directions. It does not propose a new protocol, endorse a vendor, or infer that any paper's reported results are independently reproduced.

## Primary-source evidence

1. **Narayan, Wajid and Agrawala, “Reliability Must Be A Protocol-Level Requirement of the Agentic Web,” arXiv:2612.16953v1, submitted 2026-12-10.**  
   [arXiv abstract](https://arxiv.org/abs/2612.16953) · [PDF](https://arxiv.org/pdf/2612.16953)  
   The preprint describes Agent Contract Protocol (ACP), combining persistent context handles, structured error signaling and deterministic task bounds. It reports a false-commit rate of zero for its ACP implementation under injected semantic tool-output noise, compared with nonzero rates for its MCP baseline. These are author-reported results from a preprint, not a standardized MCP conformance result or an independent replication. The reported baseline and oracle definitions need close inspection before comparing the numbers with other studies.

2. **Iannillo et al., “Tool-Calling LLM Agents Under Realistic MCP Faults: Scale Does Not Purchase Fault Tolerance,” arXiv:2610.32555v1, submitted 2026-10-23; subsequently listed as a NeurIPS 2026 poster by the University of Luxembourg research record.**  
   [arXiv abstract](https://arxiv.org/abs/2610.32555) · [University of Luxembourg record](https://orbilu.uni.lu/handle/10993/70251) · [NeurIPS 2026 downloads](https://neurips.cc/Downloads/2026)  
   MCP-Injector studies persistence-aware transport/tool faults and compares agent stacks and model sizes. Its fault-injection axis is complementary to ACP's semantic-corruption framing: a protocol can carry explicit errors and still face timeouts, lost acknowledgements, intermittent outages and duplicate effects. The paper's scale and completion findings remain reported study results; this repository does not reproduce its corpus, middleware, models or 1,350-cell matrix.

3. **Kamiński et al., “DynamicMCPBench: A Trace-Grounded, Effect-Scored Benchmark for LLM Agents over Live MCP Servers,” EMNLP 2026 Industry Track, Anthology ID 2026.emnlp-industry.202.**  
   [ACL Anthology paper](https://aclanthology.org/2026.emnlp-industry.202/)  
   The benchmark scores whether an agent reproduces task effects over live, stateful servers rather than matching a fixed tool sequence or final answer. This provides a useful evaluation boundary: protocol and retry tests should not be mistaken for successful application-state transitions. The paper's reported model/server results are not reproduced here.

## Synthesis and non-overlapping engineering implications

These works cover different failure dimensions:

| Dimension | Evidence to collect | What it cannot establish alone |
| --- | --- | --- |
| Transport/tool fault persistence | Fault schedule, timeout/error class, retry count, acknowledgement outcome | Semantic validity or correct business effect |
| Protocol/session contract | Context identity, explicit bounds, structured error and commit decision | Truth of a tool's domain data |
| Effect-level evaluation | Before/after application state and task invariants | Which protocol primitive caused an improvement |
| Semantic oracle | Expected domain predicate and evidence provenance | Correctness of the oracle itself |

A useful enterprise acceptance test should therefore preserve the raw tool response and transport outcome, validate response shape, check a domain-specific invariant, and verify the resulting state transition independently. It should report each layer separately. A single aggregate “success” metric hides where a false commitment or duplicate effect entered the system.

## Baseline interpretation and repository overlap audit — 2026-12-24

The full v1 paper changes how its headline result should be interpreted. Its §3.3 uses the same deterministic execution oracle for both protocols: ACP invokes it before commitment, while MCP is evaluated post hoc. §4.2 further includes an explicit **MCP + oracle + retry** ablation. That ablation also reports FCR = 0.000; the reported distinction from full ACP is higher TCR (0.855 versus 0.900 in the cited InterCode-Spider comparison), attributed by the authors to typed error feedback and session-level context. Thus the abstract's MCP-versus-ACP headline is not evidence that MCP cannot be made safe with an external oracle. The paper's own ablation narrows the claim to recovery efficiency/completeness and protocol-managed feedback, conditional on a deterministic oracle. These remain author-reported preprint results, not independently replicated measurements. See [the v1 methodology and baseline tables](https://arxiv.org/html/2612.16953v1#S3) and [§4.2](https://arxiv.org/html/2612.16953v1#S4).

The repository overlap check found the proposed experiment as originally written would substantially duplicate existing work:

- [PR #71](https://github.com/shai-ar/open-research/pull/71) already compares no-oracle, oracle-gated blind retry, scripted typed feedback, and lost-ack replay with an operation ID. It explicitly treats the correction as scripted and the oracle as a fixture. The paper's MCP + oracle + retry ablation is also cited as prior art there.
- [PR #89](https://github.com/shai-ar/open-research/pull/89) already crosses transient, permanent, intermittent and lost-acknowledgement schedules with bounded attempts and receiver-side operation-ID deduplication.
- [PR #67](https://github.com/shai-ar/open-research/pull/67) and [PR #68](https://github.com/shai-ar/open-research/pull/68) cover stateless transport migration and principal-bound application handles, respectively.
- [PR #90](https://github.com/shai-ar/open-research/pull/90) is a separate native SDK pagination/schema-refresh candidate and is not evidence for ACP session semantics.

Consequently, the candidate matrix below is **not authorized as a new contribution scope**: its oracle, typed-feedback, retry, lost-ack and operation-ID arms overlap #71/#89. Keep this PR as a literature and architecture review until a genuinely distinct session-contract question is specified. A future candidate would need to isolate protocol-managed context continuity and resume invariants (for example, stale contract revision, revoked handle, or interrupted task-boundary recovery) without remeasuring oracle gating or retry/idempotency. Any such design must be checked against #67/#68 first and must report safety, task completion and recovery separately. No experiment result is claimed here.

## Proposed reproducible experiment

Use a local deterministic fake MCP tool and an in-memory application-state oracle; do not connect to production services.

- **Baseline A:** transport success is treated as sufficient; retry once on a timeout.
- **Baseline B:** validate the declared structured-output schema, but do not validate domain semantics.
- **Candidate C:** bind the operation ID and expected state version to the request; validate schema and a deterministic domain predicate; only report committed success after an effect oracle confirms the intended state transition.
- **Fault matrix:** valid response; schema-invalid response; schema-valid semantic corruption; stale state version; transient timeout before effect; acknowledgement loss after effect; repeated request with the same operation ID; permanent failure.
- **Measurements:** false-success count, duplicate-effect count, rejected stale writes, retry count, terminal classification and per-case trace.
- **Acceptance:** every injected invalid/stale response is rejected; lost-ack replay does not duplicate an effect when receiver deduplication is enabled; permanent faults terminate at the configured bound; each result is reproducible from a fixed seed and emitted as machine-readable JSON.
- **Reproduction target:** Python 3.11+, standard library only; fixed seed; run unit discovery for test_protocol_reliability_matrix.py and run experiments.protocol_reliability_matrix.

This proposed design is retained only as a rejected-overlap record. The original matrix duplicates #71 and #89 and must not be implemented or counted as a new scope. Replace it only after a separately reviewed session-continuity design clears the #67/#68 overlap check.

## Enterprise applicability and limitations

For financial services, a payment or account mutation should not be reported successful solely because an MCP call returned a well-formed response; the expected ledger version and resulting transaction state must be checked. For logistics, a dispatch action should be tied to the expected shipment revision and verified against the resulting assignment state.

The proposed oracle is only as sound as its domain predicate and state source. An in-memory model cannot prove durability, isolation, distributed concurrency, authorization, remote transport behavior or exactly-once effects. Production systems still require receiver-side idempotency, durable reconciliation, access control and operational telemetry. No security vulnerability, production deployment, protocol standardization or upstream acceptance is claimed.

## Review checklist

- [ ] Inspect ACP's full protocol semantics and benchmark oracle before interpreting its FCR.
- [ ] Compare the MCP-Injector fault taxonomy with the candidate matrix and cite any omitted classes.
- [ ] Compare DynamicMCPBench's effect checkpoints with the proposed state oracle.
- [ ] Audit overlap against existing repository semantic-oracle and fault-persistence experiments before implementation.
- [ ] Implement only a distinct, testable gap; retain raw traces and exact dependency pins.
