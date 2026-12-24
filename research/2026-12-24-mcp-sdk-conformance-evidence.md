# MCP SDK conformance as an operational evidence contract

**Research date:** 2026-12-24  
**Status:** source-grounded investigation and proposed reproducibility protocol; no SDK was executed in this investigation.

## Executive finding

The official MCP Swift SDK reached version 1.0.0 on 2026-12-16 and was announced as Tier 1 on 2026-12-17. Its maintainers report full support for the non-experimental features of specification revision `2026-07-28`, a 100% pass rate across the scored client and server conformance checks for revisions `2025-11-25` and `2026-07-28`, CI on macOS and Linux, and cross-SDK interoperability checks with Go and Python (plus selected TypeScript coverage).

This is useful evidence of protocol coverage and maintenance commitments. It is not, by itself, evidence of application-level authorization correctness, tool argument validation, business semantic correctness, production availability, or behavior under a particular enterprise gateway. The release notes explicitly state that the SDK does not validate tool arguments against the declared input schema; handlers must validate them.

A further measurement caveat matters: the release page reports 100% conformance and also reports zero baseline entries. A percentage without its denominator, test inventory, exclusions, and revision mapping is not a sufficient procurement or regression signal. The conformance suite and per-revision test results should be retained alongside the headline percentage.

## Primary-source record

1. **Model Context Protocol maintainers, “The Official Swift SDK for MCP Reaches Tier 1,” 2026-12-17.**  
   https://blog.modelcontextprotocol.io/posts/swift-sdk-tier-1/  
   Reports Tier 1 status, support for `2026-07-28`, a 100% conformance pass rate across two scored revisions, macOS/Linux conformance CI, and selected Go/Python/TypeScript interoperability. It also documents stateless lifecycle, multi-round-trip requests, cache hints, request headers, authorization options, and the explicit tool-input validation boundary.

2. **modelcontextprotocol/swift-sdk, release `1.0.0`, published 2026-12-16; signed tag commit `b91d1f0`.**  
   https://github.com/modelcontextprotocol/swift-sdk/releases/tag/1.0.0  
   The release record identifies Swift 6.2.3+ and platform requirements, dual-era protocol support, the two scored conformance revisions, and transport/authentication refinements since release candidates. Treat these as maintainer release claims until independently reproduced.

3. **MCP SDK documentation for revision `2026-07-28`.**  
   https://modelcontextprotocol.io/docs/2026-07-28/sdk  
   The official tier table lists Swift among Tier 1 SDKs and notes that SDKs adopt new protocol revisions on their own schedules. This is the protocol project's current classification, not a substitute for application-specific testing.

4. **MCP maintainers, “A More Predictable Release Cycle for MCP,” 2026-11-11.**  
   https://blog.modelcontextprotocol.io/posts/mcp-release-cycle/  
   Establishes a six-month release cadence, generally targeting the last Tuesday of March and September; the next release is targeted for 2027-03-30. This makes revision pinning and explicit compatibility matrices operationally important.

## What is new relative to this repository

The repository already contains work on stateless transport and principal-bound handles (PRs #67 and #68), MCP pagination/schema behavior (#38), and model-free agent trajectory counters (#76). This investigation does not duplicate those implementation scopes.

The distinct question here is **how to turn an SDK's conformance-tier claim into a versioned, auditable deployment acceptance record**. A transport implementation can pass protocol conformance while a consuming application still fails to validate tool inputs, authorize principals, enforce idempotency, or handle stale cache entries. Those are different layers and should not be conflated.

## Proposed reproducible acceptance protocol

This is a proposal, not a completed benchmark. Pin the SDK release, conformance harness commit, protocol revision, compiler/toolchain, operating-system image, and all fixture hashes before execution.

### Baseline

Run the official MCP conformance suite against a pinned SDK release as both client and server for each scored revision. Preserve the raw machine-readable test output, test inventory, skipped/excluded cases, and exact harness commit. Do not compare percentages across revisions unless the test denominator and case identities are also compared.

### Additional application-boundary controls

Run a separate, explicitly non-conformance suite with deterministic fixtures:

- **Tool schema boundary:** send missing required fields, unknown fields, wrong JSON types, out-of-range values, and oversized payloads. Require handler-side rejection before any side effect.
- **Identity and authorization:** test unauthenticated, wrong-audience, expired, wrong-principal, and insufficient-scope requests. Assert no tool execution and no secret-bearing error response.
- **Stateless request isolation:** issue concurrent requests with distinct protocol metadata and identities; assert no cross-request state or principal leakage.
- **Multi-round-trip state:** interrupt and resume an input-required exchange; reject stale, replayed, or cross-session request state.
- **Cache correctness:** vary authorization principal and relevant request headers while exercising cache hints; ensure cached results cannot cross security boundaries.
- **Gateway/header consistency:** alter method/name/parameter headers independently of the JSON body; require deterministic rejection when the representations disagree.
- **Transport lifecycle:** exercise disconnect, reconnect, cancellation, timeout, malformed framing, and peer shutdown on each supported transport.

### Acceptance criteria

For the pinned matrix:

1. Every official scored test has a recorded pass/fail/skip outcome and immutable test identifier.
2. No unexplained skips or denominator changes are accepted as a passing regression result.
3. Every negative authorization/schema fixture produces zero application side effects.
4. Concurrent identity-isolation fixtures produce zero cross-principal observations.
5. Every failure is reproducible from the recorded command and pinned environment.
6. SDK conformance and application-boundary results are reported separately.

### Reproduction record template

Record at minimum:

- SDK repository, signed tag and full commit SHA;
- MCP specification revision;
- conformance harness repository and full commit SHA;
- compiler, dependency lock, OS image digest and architecture;
- client/server role and transport;
- test IDs, denominator, pass/fail/skip counts and raw result artifact hash;
- negative-control outcomes and side-effect counter;
- wall-clock duration and resource limits;
- exact command, environment variables (names only; never values containing credentials), and exit status.

A future implementation can use the official harness as the conformance baseline and a small application-owned fixture server for the negative controls. Until that work is run, no local pass rate or comparative SDK result is claimed.

## Enterprise applicability and trade-offs

For financial services, a Tier 1 SDK can reduce protocol-compatibility uncertainty, but payment or account tools still need independently tested principal binding, schema validation, replay protection, and durable idempotency. For logistics, cache correctness and stateless identity isolation matter when gateways route requests across workers. For regulated or public-service environments, the retained test inventory and immutable environment record support change control and audit review.

A broad cross-SDK matrix is expensive to maintain. Start with one pinned SDK/revision pair and the high-risk negative controls, then expand to other SDKs only where the deployment architecture uses them. Do not interpret a Tier 1 badge as a security certification or service-level guarantee.

## Explicit limitations

- No Swift toolchain or SDK runtime was installed or executed for this research note.
- The reported conformance and interoperability results are maintainer-published claims, not independently reproduced here.
- No production traffic, credentials, live server, or external side effect was used.
- The proposed negative controls are an evaluation design; their results do not yet exist.
- The `2026-07-28` specification is the release discussed by the sources. The next release is planned for 2027-03-30 and may change the compatibility matrix.

## Repository overlap and next action

This note is a research protocol, not a patch to the MCP specification or an upstream SDK. It is separate from the repository's existing stateless transport, identity-handle, pagination, and trajectory implementations. The next engineering step is to implement one small pinned negative-control fixture (tool-schema rejection before side effect) against an SDK already available in the repository's test environment, then retain raw test output and hashes. Do not claim SDK-wide conformance from that application-level fixture.
