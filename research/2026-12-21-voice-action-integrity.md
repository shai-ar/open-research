# Evidence-version integrity from multilingual speech to tool commit

**Research status:** CPU-only protocol prototype; the research gap and hypotheses remain provisional.

## Abstract

Streaming speech systems produce evolving transcript hypotheses, segment timestamps, language metadata and speaker labels. A downstream agent may extract an amount, name, date or instruction and prepare a tool action before the transcript has stabilized. A later recognition or diarization revision can change the evidence without changing the action proposal that was already prepared.

This project studies a narrow systems boundary: whether every simulated action argument can be bound to the exact versioned speech span and normalized extraction value that produced it, and whether that evidence remains current through confirmation and commit. The prototype records stream/segment identity, transcript revision, exact character span, speaker label, language, time range, argument name and normalized extracted value. It requires each action payload field to have a matching evidence reference, refuses confirmation while referenced evidence is provisional, and revalidates the evidence at commit.

The implementation is a CPU-only deterministic simulator over synthetic transcript events. It does not process audio, run an ASR model, authenticate a speaker, verify the semantic correctness of an extraction, call a network service, or perform external side effects.

## 1. Product capability patterns motivating the problem

Current speech and personalized-media products expose combinations of multilingual and code-mixed recognition, multiple transcription renderings, keyterm/entity prompting, streaming partial transcripts, pronunciation controls, speaker-aware processing, and personalized speech or video generation. These capabilities are relevant because the final user-facing output and structured action arguments may depend on evolving intermediate representations.

This research does not compare vendor performance or reproduce proprietary implementation details. Product capability descriptions are motivation, not independently measured evidence.

## 2. Prior-art review and scope exclusions

The initial generic action-digest prototype overlapped materially with existing agent execution research. The scope has therefore been narrowed.

| Prior work | Established contribution | What this project does not claim |
|---|---|---|
| **CapLease — Beyond Single-Use Tokens**, arXiv:2608.01710 (3 Aug 2026) | Durable authorization budgets, semantic replay prevention, canonical action binding and transactional Issue-Prepare-Commit | Novelty for durable authorization or generic replay prevention |
| **Cordon — Semantic Transactions for Tool-Using LLM Agents**, arXiv:2606.17573 (16 Jun 2026) | Task-level transaction boundaries, result lineage, staged effects, outbox, recovery and commit/abort | Novelty for task-scoped transactions, result lineage or staged side effects |
| **LIMBO — Where Does Exactly-Once Live?**, arXiv:2609.29095 (24 Sep 2026) | Duplicate effects under ambiguous outcomes, late commits, redelivery, idempotency contracts and recovery evaluation | Novelty for generic agent retry/idempotency benchmarking |
| **WALK voice-agent evaluation harness** | Recorded caller audio, authorized tool selection/arguments, spoken corrections, timing, interruption and final application state | Novelty for recorded voice-agent tool evaluation or final-state grading |
| **Partial transcripts are revisions, not confirmed commands** (industry engineering article, 26 Oct 2026) | Versioned transcript events, final-input gating, confirmation and idempotent tool execution | Novelty for transcript finality gates or basic revision adapters |
| **τ-Voice**, ICML 2026 / PMLR 306 | Full-duplex grounded voice-agent task and interaction evaluation | Novelty for general full-duplex evaluation |
| **τ-Multilingual**, arXiv:2609.35820 | Multilingual voice-agent task, interaction and generation evaluation | Novelty for multilingual evaluation |
| **Full-Duplex-Bench-v3**, arXiv:2604.04847 | Disfluencies and chained tool use | Novelty for speech-agent tool-use evaluation |
| **Model Interruption Bench**, EMNLP 2026 | Real-time interruption and correction | Novelty for interruption detection/correction |
| **TurnBench**, arXiv:2608.25218 | Turn-end and interruption evaluation | Novelty for turn-taking metrics |
| **HiKE**, EACL Findings 2026 | Korean-English code-switch ASR evaluation | Novelty for code-switch ASR |

Classical distributed-systems idempotency and retry contracts are established practice. Stable request identifiers, parameter-mismatch detection and response replay are not novel contributions here. The generic state machine in this repository is an implementation baseline, not a claimed new algorithm.

### Candidate gap

The candidate contribution is argument-level evidence provenance. Each action payload field in the simulator must map to at least one source stream/segment/revision, exact transcript span, speaker label, language, time range, and extractor-supplied normalized value. The payload value must equal that recorded extraction value. The evidence must still be current and final at confirmation and commit.

This is stricter than a transcript-finality gate: it checks which span and normalized extraction record supports each field, and rechecks that evidence at the commit boundary. It still does not establish that the normalized extraction itself is correct. Initial search has not established that no prior benchmark or system evaluates this exact combination; novelty remains provisional pending a deeper paper, code, dataset and task-definition review.

## 3. Research questions and hypotheses

**RQ1.** How often do transcript revisions after action preparation change an action-relevant entity, amount, date or speaker attribution?

**RQ2.** Does binding each action field to a versioned transcript span and normalized extraction record prevent stale or misbound action commits that action-argument validation alone cannot detect?

**RQ3.** What are the interaction and latency costs of requiring finalized, revalidated source evidence before an irreversible action?

Hypotheses:

1. Binding an action only to normalized arguments misses changes in the underlying transcript evidence after proposal creation.
2. Versioned evidence references over transcript span, revision, speaker label, language and timing can detect stale source evidence before commit.
3. Requiring every simulated action field to have an evidence reference and revalidating it at commit reduces stale-evidence acceptance, at a measurable confirmation-restart and latency cost.
4. Word error rate, tool accuracy and final task success alone conceal source-evidence lineage failures.

## 4. Protocol model

The prototype has two layers.

### Transcript evidence ledger

Each segment is keyed by stream and segment ID and carries:
- monotonically increasing revision;
- transcript text;
- speaker label (not authenticated identity);
- language tag;
- start and end timestamps;
- provisional/final state.

An evidence reference adds:
- exact character offsets and quoted text;
- action argument name;
- extractor-supplied normalized value.

A same-revision identical delivery is idempotent. Conflicting content at the same revision and stale lower revisions are rejected. The evidence digest includes segment identity, revision, exact span, argument name, normalized value, speaker label, language, timestamps and finality. Any later revision invalidates the captured reference, including speaker reassignment or timing changes.

### Action authorization

The action proposal binds its canonical arguments to the evidence digest. Every payload key must have a corresponding evidence reference, and its value must equal the recorded normalized extraction value. Confirmation requires current final evidence. Commit revalidates both source evidence and argument/value binding. If evidence changes after confirmation, commit fails closed; the proposal must be rebound and reconfirmed.

The equality check proves consistency between the recorded extraction and the action payload only. It does not prove that the extraction correctly interpreted the audio, nor does it authenticate the speaker.

The generic action state machine also demonstrates digest/revision-bound confirmation and idempotent receipt replay. Those generic properties are established prior art and are not the claimed research novelty.

## 5. Executable artifacts

- tools/speech_evidence_protocol.py — versioned transcript ledger and evidence-bound action protocol.
- tools/voice_action_protocol.py — generic action confirmation/idempotency reference baseline.
- tests/test_speech_evidence_protocol.py — source-span, argument-binding, transcript revision and stale-commit tests.
- tests/test_voice_action_protocol.py — generic action protocol invariants and negative controls.

Run from repository root: python3 -m unittest discover -s tests -v

The current isolated local suite ran **24 tests: OK** (13 generic action protocol tests and 11 speech evidence tests). Coverage includes:
- action argument differing from its extracted span value;
- missing evidence reference for an action field;
- provisional/final transcript gating;
- ASR revision after confirmation;
- speaker reassignment;
- conflicting same-revision content and idempotent duplicate delivery;
- exact span mismatch and malformed evidence references;
- rebinding and reconfirmation after transcript revision;
- stale action confirmation, idempotency conflict and deterministic receipts.

The complete code/test revision 5098b5070c725a4fa49ff5944d8d858d2fa5adc2 passed repository unittest discovery and execution-hook tests; workspace synchronization also passed at that exact head. The final repository-head CI and workspace results are tracked in PR #48. These checks validate the prototype and repository integration, not audio-model behavior.

## 6. Next controlled experiment

Compare five policies on the same deterministic trace set:

A. Action-argument confirmation only.

B. Action confirmation plus transcript-finality gate.

C. Action confirmation plus versioned source-span references.

D. C plus normalized-value-to-action-argument equality.

E. D plus commit-time evidence revalidation.

Inject:
- partial-to-final transcript revisions;
- number and currency corrections;
- code-switch language metadata changes;
- speaker reassignment;
- late transcript revisions after confirmation;
- duplicate segment deliveries;
- missing or conflicting extraction-to-argument mappings;
- delayed tool acknowledgements and retries.

Use synthetic traces first, then public/licensed audio only after dataset review. For audio experiments, retain original source-time offsets and independent human annotation of action-relevant spans. Do not treat synthetic transcript tests as ASR performance evidence.

### Primary metrics

- stale-evidence commits accepted;
- wrong action-argument commits accepted;
- action fields without evidence references;
- normalized extraction/action argument mismatches;
- confirmation invalidations and re-confirmation count;
- evidence span and speaker-attribution mismatch rate;
- correct final action-state rate;
- duplicate external effects under a tool contract with explicit idempotency;
- p50/p95/p99 confirmation and commit latency overhead;
- per-language, code-switch, entity type and speaker-change stratification.

Acceptance requires zero stale-evidence commits in the deterministic invariant suite, negative controls that demonstrate failures in weaker policies, raw per-trace receipts, pinned source/dependency versions, and reproducible commands. Real audio/model results must be reported separately from protocol-simulator results.

## 7. Limitations and production requirements

The prototype has no raw audio, ASR model, durable storage, concurrent writer control, cryptographic principal authentication, transaction outbox, or external effect sink. Speaker labels are diarization metadata, not identity verification or authorization. The normalized extraction value is supplied by the caller of this simulator; matching it to an action argument does not prove semantic correctness or fidelity to the original audio.

Production use would require durable atomic transcript revisions, authenticated confirmation, concurrency-safe compare-and-swap or transaction boundaries, downstream idempotency/reconciliation, privacy controls for audio retention, and compensating actions where the downstream system is not transactional.

Exactly-once external effects cannot be promised by this simulator. A downstream service must provide idempotency or a reconciliation mechanism to resolve a lost acknowledgement safely.

## 8. Enterprise applicability

The failure mode applies to contact-centre workflows, financial-service requests, logistics dispatch, public-service intake and administrative automation. Names, amounts, dates and identifiers must remain traceable to the exact source span and extraction record used when an action is confirmed. The prototype uses synthetic transcript strings and performs no real-world action.

## 9. References

- Jinghan Xu et al., **Beyond Single-Use Tokens: Durable Authorization State for Replay-Resistant LLM Agent Actions**, arXiv:2608.01710, 3 Aug 2026. https://arxiv.org/abs/2608.01710
- Zheng Chen et al., **Cordon: Semantic Transactions for Tool-Using LLM Agents**, arXiv:2606.17573, 16 Jun 2026. https://arxiv.org/abs/2606.17573
- Jiapeng Li, **Where Does Exactly-Once Live? Model, Harness, and Tool-Contract Effects on Duplicate Side Effects in LLM Agents**, arXiv:2609.29095, 24 Sep 2026. https://arxiv.org/abs/2609.29095
- WALK recorded voice-agent evaluation harness: https://github.com/openai/openai-cookbook/tree/main/examples/audio/duplex_voice_agent_evaluation/walk_harness
- Udit Goenka, **Partial transcripts are revisions, not confirmed commands**, 26 Oct 2026. https://60db.ai/blog/partial-transcripts-are-revisions-not-confirmed-commands
- Malcolm Featonby, **Making retries safe with idempotent APIs**, AWS Builders' Library, 15 Jan 2021. https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/
- Soham Ray et al., **τ-Voice: Benchmarking Full-Duplex Voice Agents on Real-World Domains**, ICML 2026, PMLR 306. https://proceedings.mlr.press/v306/ray26a.html
- **τ-Multilingual: Benchmarking Voice Agents Across Languages**, arXiv:2609.35820, 21 Sep 2026. https://arxiv.org/abs/2609.35820
- **Full-Duplex-Bench-v3**, arXiv:2604.04847, 6 Apr 2026. https://arxiv.org/abs/2604.04847
- **Model Interruption Bench**, EMNLP 2026. https://aclanthology.org/2026.emnlp-main.2349/
- **TurnBench**, arXiv:2608.25218. https://arxiv.org/abs/2608.25218
- Gio Paik et al., **HiKE: Hierarchical Evaluation Framework for Korean-English Code-Switching Speech Recognition**, EACL Findings 2026. https://aclanthology.org/2026.findings-eacl.33/

---

**Status:** 24 local unit tests pass on the isolated simulator. Code-head repository CI and workspace synchronization passed at 5098b5070c725a4fa49ff5944d8d858d2fa5adc2. Documentation/README refresh and final exact-head CI remain pending. No audio benchmark result, model comparison, production deployment or formal security proof is claimed.
