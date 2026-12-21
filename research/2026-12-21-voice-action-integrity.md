# Authorization integrity for multilingual voice-agent tool actions

**Research status:** initial executable protocol prototype; hypotheses remain provisional.

## Abstract

Speech agents increasingly combine multilingual recognition, code-mixed transcription, entity and keyterm preservation, streaming speech generation, speaker-aware processing, and tool execution. These capabilities create a systems boundary that ordinary speech metrics do not measure: whether the action eventually executed is still the action the user most recently confirmed.

This study isolates that boundary. It proposes a deterministic protocol that binds confirmation to a canonical payload digest and revision, invalidates confirmation after correction, rejects conflicting idempotency-key reuse, and returns a stable receipt for duplicate commit attempts. The first implementation is a CPU-only reference simulator with no speech model, network connection, or external side effect. It does not claim to solve recognition or semantic understanding.

## 1. Motivation from current product capabilities

Current public technical documentation describes production speech stacks with:
- multilingual and code-mixed speech recognition;
- multiple transcription representations, including verbatim, transliterated, translated and code-mixed output;
- keyterm prompting and entity preservation;
- real-time partial transcripts and streaming speech synthesis;
- pronunciation controls and speaker-aware processing;
- variable-driven personalized speech and media generation.

These are product capability descriptions, not independently reproduced performance results. They motivate a general engineering question: how should an application preserve critical entities and authorization state as content passes between recognition, dialogue, tools and generated output?

The research is vendor-neutral. It does not reverse-engineer or make comparative performance claims about any commercial implementation.

## 2. Prior-art boundary

The broad idea of evaluating full-duplex or multilingual voice agents is not new. Relevant prior work includes:

| Work | Scope already covered | Boundary retained here |
|---|---|---|
| τ-Voice, ICML 2026 / PMLR 306 | Grounded task completion and full-duplex interaction | Not proposing another general voice-agent benchmark |
| τ-Multilingual, arXiv:2609.35820 | Multilingual task, interaction and generation evaluation | Not claiming novelty for multilingual evaluation |
| Full-Duplex-Bench-v3, arXiv:2604.04847 | Human disfluencies and chained API calls | Not claiming novelty for tool-use evaluation in voice |
| Model Interruption Bench, EMNLP 2026 | Real-time content-aware interruption and correction | Not proposing another interruption-detection task |
| TurnBench, arXiv:2608.25218 | Turn-end and interruption event evaluation | Not proposing a turn-taking benchmark |
| HiKE, EACL Findings 2026 | Hierarchical Korean-English code-switch ASR evaluation | Not proposing another code-switch ASR benchmark |

The candidate gap is narrower: a machine-checkable authorization protocol for tool actions after an upstream content correction. The key invariant is that confirmation applies to one exact payload revision, not merely to a conversation, turn or action identifier.

This is a candidate gap, not a novelty guarantee. A full related-work review must inspect the papers, repositories, task definitions and licenses before a paper submission.

## 3. Research question and hypotheses

**Research question:** Can a deterministic, model-independent action protocol prevent stale or duplicate tool commits after a proposal is corrected or retried?

Hypotheses:

1. Action-ID-only confirmation can permit a stale payload after correction. Digest-and-revision-bound confirmation rejects it.
2. Idempotency keys must be bound to action identity, payload digest and revision; conflicting reuse must fail closed.
3. Repeated commit attempts for the same confirmed proposal can return a byte-identical receipt without recording a second commit.
4. Aggregate task completion is insufficient to characterize authorization integrity; stale-commit, conflicting-key and duplicate-commit rates are more direct measures.

## 4. Protocol model

The prototype implements these transitions:

1. **Prepare:** canonicalize the payload and calculate SHA-256 digest; start at revision 1.
2. **Confirm:** accept confirmation only for the current digest and revision.
3. **Correct:** replace the payload, increment revision, and invalidate prior confirmation.
4. **Commit:** require a matching confirmation; bind the idempotency key to action, digest and revision; emit a deterministic receipt.
5. **Replay:** a duplicate request with the same key, action, digest and revision returns the same receipt. Reuse for a different action, digest or revision is rejected.
6. **Cancel:** clear confirmation and prevent a later commit.

The prototype is deliberately in-memory. It models protocol semantics, not durable crash recovery or a real downstream transaction.

## 5. Executable artifact

Implementation: `tools/voice_action_protocol.py`

Tests: `tests/test_voice_action_protocol.py`

Run from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

The test set covers:
- successful confirmed commit;
- correction invalidating an earlier confirmation;
- new confirmation for the corrected payload;
- duplicate commit returning an identical receipt;
- idempotency-key conflict rejection;
- rejection of a prior-revision idempotency receipt after a payload reversion;
- prevention of a second commit under a new key;
- cancellation and missing-confirmation rejection;
- canonical payload validation;
- deterministic trace output;
- an intentionally unsafe action-ID-only negative control.

## 6. Initial local result

On the isolated CPython environment used to develop this artifact:

```text
Ran 13 tests
OK
```

All 13 tests passed locally after the revision-bound idempotency correction. The exact code revision `40d40254fd5f379ad4d68946346187b9120ca162` passed the full repository test workflow [50777521398](https://github.com/shai-ar/open-research/actions/runs/50777521398) and workspace synchronization [50777521385](https://github.com/shai-ar/open-research/actions/runs/50777521385). A documentation-only evidence refresh follows that code revision and requires its own final exact-head CI check.

These are unit-test and repository CI results for the in-memory simulator only. They are not evidence about a speech model, real tool server, persistent database, distributed concurrency, production deployment, or exactly-once external side effects.

The negative control demonstrates the design flaw structurally: an action-ID-only approval remains present after the payload changes. The protocol tests separately assert that the corrected proposal cannot commit until it receives a new confirmation. The revision-replay test seeds a prior durable idempotency receipt to model recovery state and checks that a later revision cannot reuse it. These are tests of the simulator's stated invariants, not empirical estimates of failure frequency in deployed systems.

## 7. Acceptance criteria for the next experiment

| Property | Acceptance |
|---|---|
| Stale confirmation | Zero stale commits accepted |
| Missing confirmation | Zero commits accepted |
| Changed payload | Previous confirmation invalidated |
| Duplicate same-key request | Same receipt; one commit transition |
| Conflicting key reuse | Rejected before commit |
| Prior revision receipt | Cannot replay for a later revision |
| Cancellation | No subsequent commit |
| Determinism | Identical receipts and traces for identical fixed inputs |
| Evidence | Raw trace set, exact source revision and CI run linked |

The next experiment should compare a naive action-ID-only baseline with digest-only confirmation, digest-plus-revision confirmation, and digest-plus-revision with replay receipts. It should report per-trace outcomes and protocol overhead. Do not mix speech recognition latency into protocol overhead.

## 8. Limitations and production requirements

The implementation has no persistence, locking, process-restart recovery, authorization principal, cryptographic signature, or external tool adapter. Its Python object state is not a trusted security boundary. A production design would require durable atomic storage, authenticated principals, concurrency control, transaction/outbox integration, downstream idempotency support, and compensation for non-transactional side effects.

Exactly-once effects cannot be promised by this local simulator. If a downstream service accepts an action but loses the response, the caller cannot infer whether the effect occurred unless the downstream service supports a stable idempotency key or a reconciliation API.

The protocol also cannot determine whether a transcript reflects what the speaker intended. It only constrains execution after an action proposal and explicit confirmation have been formed.

## 9. Enterprise applicability

The failure mode is relevant to contact-centre workflows, financial-service requests, logistics dispatch, public-service intake and administrative automation. Names, amounts, dates and identifiers must remain bound to the exact action the user confirmed. The prototype uses synthetic values and performs no real-world action.

## 10. References

- Soham Ray et al., **τ-Voice: Benchmarking Full-Duplex Voice Agents on Real-World Domains**, ICML 2026, PMLR 306. https://proceedings.mlr.press/v306/ray26a.html
- **τ-Multilingual: Benchmarking Voice Agents Across Languages**, arXiv:2609.35820, 21 September 2026. https://arxiv.org/abs/2609.35820
- Guan-Ting Lin et al., **Full-Duplex-Bench-v3: Benchmarking Tool Use for Full-Duplex Voice Agents Under Real-World Disfluency**, arXiv:2604.04847, 6 April 2026. https://arxiv.org/abs/2604.04847
- Shih-Yun Shan Kuan et al., **Model Interruption Bench: Evaluating Real-Time Error Correction in Full-Duplex Voice Agents**, EMNLP 2026. https://aclanthology.org/2026.emnlp-main.2349/
- **TurnBench: A Multi-Domain Benchmark for Turn-Taking Dynamics in Spoken Dialogue**, arXiv:2608.25218. https://arxiv.org/abs/2608.25218
- Gio Paik et al., **HiKE: Hierarchical Evaluation Framework for Korean-English Code-Switching Speech Recognition**, EACL Findings 2026. https://aclanthology.org/2026.findings-eacl.33/
- Public multilingual speech recognition and output-mode documentation: https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras
- Public streaming speech-generation and pronunciation-control documentation: https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul

---

**Status:** prototype, 13 local unit tests, exact code-head repository CI and workspace synchronization passed. Final documentation-head CI, durable storage, concurrency tests, and empirical evaluation with actual voice systems remain open.
