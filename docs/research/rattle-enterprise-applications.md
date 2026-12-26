# Rattle in enterprise systems: 45 candidate application patterns

**Research snapshot:** 2026-12-21  
**Status:** opportunity analysis; no enterprise deployment, customer adoption, or production suitability is claimed.

## Executive assessment

[Rattle](https://github.com/anthropics/rattle) is an experimental Rust-like, dependently typed systems language. Functions can state `requires`/`ensures` contracts in AnTT; proof obligations are generated over MIR, and verified backends carry semantic-preservation theorems to x86-64 Linux executables. The project also includes a formal x86/Linux process model. This makes Rattle most interesting for *small, high-assurance components with crisp state invariants*, not as a drop-in language for whole enterprise platforms.

Anthropic labels the repository a **research preview**, says it is **not maintained and not accepting contributions**, and warns that it is **not security audited and should not be used for deployment or verification of untrusted or malicious code**. The language and standard library are incomplete and currently support x86-64 Linux only. Consequently, every item below is a candidate for architecture exploration or a future controlled evaluation—not a recommendation to deploy Rattle today.

### What can and cannot be inferred

| Evidence | What it supports | What it does not support |
|---|---|---|
| Function contracts and MIR proof obligations | Candidate components can state input preconditions and output/state invariants and discharge proof goals | That business requirements are complete or correctly specified |
| Verified backend theorem | For the supported path and stated assumptions, backend lowering preserves MIR semantics | Correctness of the entire frontend, OS, hardware, dependencies, FFI, or operational environment |
| Verified examples (expression compiler, zlib, ray tracer) | Nontrivial verified implementations are demonstrated in the repository | Enterprise adoption, independent performance replication, or production readiness |
| AnTT proof assistant and x86/Linux model | A path to mechanized specifications and lower-level reasoning | An independently audited or fully verified toolchain |

The surface frontend's translation to MIR is trusted; the threat model also identifies assumptions about AnTT/toolchain bootstrap, foreign code and dependencies, build inputs, machine model correspondence, Linux behavior, resource exhaustion, and runtime environment. A proof is only as useful as its specification and trusted base. In particular, contracts must not silently model an external database, payment rail, identity provider, device, or network as more reliable than it is.

### Additional soundness caveats documented by Anthropic

The short threat-model summary is not the full risk picture. The current upstream detail pages disclose material known limitations in both the proof assistant and the Rattle frontend:

- **AnTT has known open false-acceptance paths.** Its [soundness record](https://github.com/anthropics/rattle/blob/main/antt/docs/soundness-record.md) currently says that eight categories of false statements are known to remain open. It also says the list is not exhaustive. These are upstream-maintainer disclosures, not independently audited findings.
- **The cache is explicitly identified as AnTT's weakest part.** The upstream record says more than half of the false statements it knows AnTT previously accepted involved the cache. It documents stale-cache and cross-build/interface hazards and prescribes empty, isolated cache/output directories and full rebuilds after edits. That procedure is a mitigation, not proof that all cache failure modes are closed.
- **The elaborator can misread source statements.** The AnTT overview and threat-model details describe open cases where inferred terms, tactics, implicit arguments, instances, imports, operators or interfaces can make an axiom mean something different from its apparent text. A printed theorem statement may not expose every discrepancy.
- **Rattle's frontend is a separate trusted boundary.** The Rattle threat-model details say source-to-MIR translation is not proved correct and can silently miscompile some programs. The same document reports that an AI-assisted review found about 40 frontend bugs and more than a dozen additional ways contracts could mislead; some were still open at the time of that document. Those counts are Anthropic's own report, not independent reproduction.
- **A proof does not establish progress or resource safety.** The threat model allows aborts from stack, heap, thread or table exhaustion; stack overflow can satisfy a contract vacuously. Blocking system calls and scheduler starvation also limit termination claims.

The AnTT README describes a slow-kernel path for rechecking selected finished terms with a fresh cache, but this does not verify the entire Rattle source-to-MIR frontend, build driver, external environment or operational behavior. The practical conclusion is stronger than “not independently audited”: **do not use Rattle or AnTT proof results as a production assurance control today**, consistent with the upstream repository's explicit no-production warning. For enterprise work, use these examples to identify invariants worth specifying, then prototype and independently check them in a mature supported verification ecosystem.

## Enterprise opportunity catalogue

**Scoring:** *Strong* means a bounded algorithm or state machine with a tractable pure core; *Conditional* means substantial external-system or domain assumptions must be isolated; *Exploratory* means likely integration, platform, or proof-scale gaps. All scores are analyst assessments, not measured Rattle results.

### Financial services and payments

| # | Candidate component | Proof target / invariant | Fit | Enterprise boundary and evaluation idea |
|---:|---|---|---|---|
| 1 | Payment amount and currency normalization | No overflow; rounding mode and scale preserved; invalid currency/scale rejected | Strong | Pure deterministic core; property-test against a decimal reference implementation and adversarial boundary values |
| 2 | Double-entry ledger posting kernel | Debits equal credits; account balances transition according to posting rules; replay is idempotent by transaction key | Strong | Prove local transition function only; database isolation, durability and exactly-once delivery remain external. Model-check concurrent/replayed command sequences |
| 3 | Settlement netting calculation | Net positions conserve total value; sign and rounding rules are explicit | Strong | Compare against a high-precision oracle over generated portfolios and extreme values |
| 4 | Fee, tax and interest calculation | Piecewise tariff rules, monotonicity where specified, caps/floors and rounding invariants | Strong | Jurisdictional rules require human/legal ownership; test boundary dates and rate changes |
| 5 | Risk-limit and exposure accumulator | Exposure updates never bypass configured bounds; aggregation cannot wrap | Strong | Prove arithmetic/update core; feeds and stale market data are not proved. Differential-test fixed-point arithmetic |
| 6 | Payment message parser and canonicalizer | Parsing is total over accepted inputs; canonical encoding round-trips; malformed lengths fail closed | Conditional | Byte parser is a bounded target, but hostile-input production use is barred by current preview warning. Fuzz in a separate safe implementation |
| 7 | Collateral haircut and margin calculation | Asset eligibility, haircut ordering, concentration caps and rounding are internally consistent | Conditional | Policy inputs need versioned provenance; evaluate generated portfolios against an independently implemented oracle |

### Insurance and actuarial operations

| # | Candidate component | Proof target / invariant | Fit | Enterprise boundary and evaluation idea |
|---:|---|---|---|---|
| 8 | Premium rating kernel | Rating factors combine according to explicit tables; caps, floors and rounding are respected | Strong | Prove calculation core, not fairness, actuarial validity or regulatory approval; test table-version migration |
| 9 | Policy coverage limit calculation | Coverage, deductible and aggregate limits compose without exceeding policy semantics | Strong | Contract interpretation remains external; use synthetic policy fixtures and golden cases |
| 10 | Claims reserve arithmetic | Reserve movements reconcile to ledger deltas and preserve nonnegative constraints where required | Strong | Inputs and reserving assumptions require actuarial governance; compare to current production calculator offline |
| 11 | Reinsurance allocation engine | Ceded amounts satisfy treaty layer attachment, exhaustion and aggregate caps | Conditional | Treaty wording and event aggregation are complex; use executable treaty examples and invariant checks |
| 12 | Claims workflow state-transition kernel | Only permitted transitions occur; terminal states cannot be reopened without explicit authority | Strong | Prove state machine, not adjuster decisions or external workflow delivery; enumerate transition graph and invalid events |

### Healthcare administration and life sciences operations

| # | Candidate component | Proof target / invariant | Fit | Enterprise boundary and evaluation idea |
|---:|---|---|---|---|
| 13 | Medical billing arithmetic and code bundling rules | Totals, modifiers and mutually exclusive combinations follow a versioned rule set | Conditional | No clinical efficacy claim; coding policy changes require expert review. Compare synthetic claims with a rule oracle |
| 14 | Prior-authorization workflow state machine | Required evidence states precede approval/denial; no silent skip of mandatory review | Strong | Prove workflow transitions only; eligibility and clinical judgment remain human/provider decisions |
| 15 | Medication inventory quantity and unit conversion | Units, pack sizes and quantity arithmetic are dimensionally consistent | Conditional | Do not prove prescribing correctness; use synthetic inventory data and explicit unit definitions |
| 16 | Clinical-trial visit-window scheduler | Visit windows and precedence constraints are satisfied under stated calendar rules | Strong | Protocol interpretation and time-zone/calendar services are external; property-test DST and leap-year boundaries |
| 17 | Pharmacovigilance case deduplication key logic | Canonical identity and duplicate relation are deterministic and transitive under declared fields | Conditional | Clinical case equivalence cannot be reduced to a simplistic key; expert adjudication remains required |

### Manufacturing, logistics and industrial systems

| # | Candidate component | Proof target / invariant | Fit | Enterprise boundary and evaluation idea |
|---:|---|---|---|---|
| 18 | Unit conversion and dimensional arithmetic | Conversions preserve dimensions and defined precision bounds | Strong | A promising small library; compare against SI reference vectors and overflow cases |
| 19 | Production recipe / bill-of-materials expansion | Component quantities and substitutions conserve declared material requirements | Strong | Inventory availability and process yield are external; test nested assemblies and cycles |
| 20 | Batch genealogy and lot transformation ledger | Input lots and output lots reconcile; lineage links are not dropped during split/merge | Strong | Prove local lineage updates, not distributed persistence; replay generated split/merge histories |
| 21 | CNC command or machine-motion planning kernel | Coordinates, bounds and allowed transitions satisfy machine-specific constraints | Exploratory | Hardware, physical process and safety certification are not proved; current preview is not for deployment |
| 22 | Warehouse slotting constraint solver core | Capacity, compatibility and location constraints hold for every generated assignment | Conditional | Optimization quality is separate from feasibility proof; compare feasible output and runtime to baseline |
| 23 | Fleet route cost and capacity accounting | Route loads, capacity and declared cost arithmetic remain consistent across stops | Strong | Traffic, maps and live vehicle state are external; verify deterministic route evaluator |
| 24 | Cold-chain threshold/event accumulator | Temperature excursion duration and threshold logic are computed without gaps or overflow | Strong | Sensor calibration, sampling gaps and alert delivery remain external; test irregular timestamps and missing samples |

### Cloud, distributed infrastructure and cybersecurity

| # | Candidate component | Proof target / invariant | Fit | Enterprise boundary and evaluation idea |
|---:|---|---|---|---|
| 25 | Authorization policy decision kernel | Deny-by-default, role/attribute constraints and explicit policy precedence | Conditional | Prove pure decision function; identity freshness, policy distribution and enforcement points remain outside |
| 26 | Capability token parser and scope checker | Token structure, scope subset and expiry comparisons are exact | Conditional | Do not deploy unaudited parser; test malformed encodings and clock-boundary fixtures in isolation |
| 27 | Resource quota and admission accounting | Allocation never exceeds configured quota; release cannot underflow | Strong | Prove local accounting state machine; concurrent distributed coordination remains external |
| 28 | Retry/backoff and deadline arithmetic | Retry budget, monotonic deadline and overflow behavior are bounded | Strong | Does not prove network delivery or scheduler fairness; simulate jitter and clock discontinuity separately |
| 29 | Replicated log entry validation | Sequence, epoch and checksum relationships are consistent | Exploratory | Consensus safety requires whole-protocol reasoning and concurrency model; a local validator alone is insufficient |
| 30 | Object-store manifest and chunk-index validator | Chunk ranges are non-overlapping/complete; lengths and hashes map to manifest | Strong | Storage durability and hash implementation trust are external; fuzz manifests and compare reconstructed bytes |
| 31 | Binary protocol framing | Frame lengths, offsets and state transitions cannot escape declared buffers | Strong | Useful as a parser-core research target, not for untrusted deployment under current warning |
| 32 | Firewall rule normalization and conflict detection | Rule precedence and shadowing are deterministic under a formal policy model | Conditional | Network-device semantics and rollout are external; compare decisions to vendor/device simulators |
| 33 | Secrets lease lifecycle state machine | Issue/renew/revoke/expire transitions obey monotonic lifecycle invariants | Strong | Secret storage, cryptographic entropy and distributed revocation are outside the pure core |
| 34 | Certificate validity and chain-policy evaluator | Validity windows, path constraints and policy flags are evaluated consistently | Conditional | Trust anchors, revocation freshness and parser implementation are critical external dependencies |

### Enterprise data, software delivery and AI infrastructure

| # | Candidate component | Proof target / invariant | Fit | Enterprise boundary and evaluation idea |
|---:|---|---|---|---|
| 35 | Schema evolution compatibility checker | Declared backward/forward compatibility rules are applied consistently | Strong | Schema semantics and downstream consumers need explicit modeling; generate schema pairs |
| 36 | ETL record transformation kernel | Field mappings preserve required values and reject invalid/null conversions | Strong | Does not prove pipeline completeness, source correctness or delivery; differential-test transformations |
| 37 | Data partition/range planner | Partitions cover the intended keyspace exactly once with no overlap | Strong | Distributed execution and skew remain external; exhaustive small-domain model tests |
| 38 | Feature-vector normalization and quantization | Bounds, scale and saturation behavior are exact and deterministic | Strong | Does not prove model quality or numerical equivalence on all accelerators; compare against reference kernels |
| 39 | Model-serving request admission and batching state | Queue limits, request ownership and batch accounting remain consistent | Conditional | Scheduler concurrency, GPU kernels and latency SLOs need separate validation |
| 40 | Agent tool-argument validation kernel | Typed arguments satisfy schema constraints and forbidden combinations are rejected | Strong | Does not prove agent intent, prompt safety, connector authorization or remote side effects; use policy and adversarial fixtures |
| 41 | Agent action transaction planner | Preconditions, dependency order and compensation states are valid | Conditional | Tool outcomes are nondeterministic; prove planner state transitions, not successful external execution |
| 42 | MCP resource and pagination cursor validator | Cursor progression is monotonic; page boundaries do not duplicate or omit locally modeled entries | Strong | Server consistency and authorization filtering remain external; compare generated pagination traces |
| 43 | Build artifact manifest verifier | Artifact identity, declared file set and digest metadata are internally consistent | Strong | Supply-chain trust, signing keys and CI runner integrity are external; verify deterministic manifest generation |
| 44 | Workflow approval and segregation-of-duties kernel | Conflicting roles cannot satisfy incompatible approval steps | Strong | Identity and organizational policy are external; model-check role/transition combinations |
| 45 | Financial/operational reconciliation diff engine | Difference categories and totals reconcile; no record is silently lost in normalization | Strong | Source-system completeness and business classification require review; test shuffled, duplicated and missing records |

## Prioritization

The most credible future pilots are small deterministic kernels with a clear reference oracle and low dependence on foreign calls:

1. **Double-entry posting transition (#2):** valuable enterprise invariant; isolate pure state transition from database transaction semantics.
2. **Payment/fee arithmetic (#1, #4):** bounded arithmetic with high consequence and strong differential-test oracles.
3. **Quota and retry accounting (#27, #28):** reusable infrastructure primitives and explicit state invariants.
4. **Manifest/chunk validation (#30):** byte/range invariants and reproducible generated fixtures.
5. **Agent tool-argument validation (#40):** directly relevant to agent systems while keeping authorization and intent outside the proof boundary.
6. **MCP pagination cursor logic (#42):** narrow protocol state with generated trace tests.
7. **Workflow segregation-of-duties (#44):** explicit finite-state model and exhaustive role combinations.
8. **Data partition planner (#37):** exact coverage/no-overlap properties with exhaustive small-domain testing.

These are proposed evaluations only. Before a pilot, confirm the language/compiler can build on a supported environment, reproduce the upstream examples, pin the exact upstream revision and toolchain, and review the current threat model. Do not place production data, credentials, proprietary algorithms or hostile inputs into this research preview.

## Evaluation protocol for a future proof-of-concept

For each selected component:

1. Define a language-independent mathematical specification and a separately implemented reference oracle.
2. Enumerate preconditions, postconditions, state invariants, overflow semantics, error behavior and explicit environmental assumptions.
3. Implement a baseline in a mature supported language; record tests, throughput, latency, memory, binary size and build time.
4. Port only the pure deterministic kernel to Rattle; pin repository commit, Rust/Bazel dependencies, host OS and x86-64 environment.
5. Generate boundary, property-based and adversarial fixtures. Differential-test outputs and state transitions against the oracle.
6. Record every proof goal, proof-check result, build artifact hash and any trusted/foreign boundary. A successful proof is not a substitute for testing liveness, resource exhaustion, availability or business correctness.
7. Report proof-maintenance effort, compile time, runtime performance, binary footprint and engineer review time. Do not infer productivity or defect-rate improvements from a single example.

**Acceptance gates:** exact source revision and build instructions; reproducible clean build; proof checks pass; differential/property tests pass; negative controls fail as expected; no undocumented axioms or foreign-code escape hatches; explicit trusted-base review; performance comparison against a pinned baseline; documented operational assumptions. A failed gate is reported, not waived.

## Limitations and decision

Rattle's current status prevents a production recommendation. Its formal guarantees are conditional on the correctness of the trusted base and the adequacy of the contracts/specifications. The documented model is x86-64 Linux-specific; the frontend, bootstrap chain, AnTT implementation, OS/hardware correspondence and external dependencies remain material trust boundaries. Resource exhaustion and blocking I/O also affect liveness. A proof that a program meets a weak or incomplete contract can still certify the wrong business behavior.

For near-term enterprise work, use this catalogue to identify *where formal methods would pay off*, then prototype specifications and reference tests in a supported ecosystem (for example Rust plus an established verification/model-checking tool) until Rattle's security, maintenance, portability and toolchain status materially changes.

## Primary sources

All sources below are upstream project documentation, read on 2026-12-21. The repository currently presents a research preview and its main branch may change; pin a commit before any reproduction.

1. Anthropic, **Rattle repository README** — https://github.com/anthropics/rattle — project goals, preview status, demos and explicit no-production warning.
2. Anthropic, **Rattle language architecture** — https://github.com/anthropics/rattle/blob/main/rattle/README.md — contracts, AnTT obligations, MIR, verified backend and trusted frontend.
3. Anthropic, **Rattle threat model** — https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md — guarantees conditional on trusted base, environment assumptions and resource/liveness limits.
4. Anthropic, **Rattle guide** — https://github.com/anthropics/rattle/blob/main/rattle/docs/GUIDE.md — contracts, proofs and language workflow.
5. Anthropic, **Verified expression compiler example** — https://github.com/anthropics/rattle/tree/main/rattle/examples/exprc — end-to-end example and reproducible build/run commands.
6. Anthropic, **AnTT README** — https://github.com/anthropics/rattle/blob/main/antt/README.md — proof assistant design and research-preview status.
7. Anthropic, **Agent skills and repository instructions** — https://github.com/anthropics/rattle/blob/main/AGENTS.md — project-specific instructions; read the Rattle and AnTT skills before attempting source contributions.

### Source and claim audit

- The language capabilities, demo claims and warnings above are attributed to Anthropic's own repository. They are **author-reported project documentation**, not independently reproduced results.
- The 45 enterprise entries, fit scores and evaluation ideas are analyst-generated hypotheses. No customer deployment, quantified ROI, measured performance, security certification or adoption evidence is asserted.
- The zlib performance comparison and ray-tracer performance statements in the upstream README are preliminary author claims; they are not used as enterprise benchmark evidence here.
- This catalogue is intentionally biased toward deterministic components whose invariants can be stated independently. It excludes claims that Rattle can prove an entire distributed enterprise workflow, guarantee service availability, or secure an agent end-to-end.
