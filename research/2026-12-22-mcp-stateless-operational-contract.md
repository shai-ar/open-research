# MCP stateless transport: operational contract and migration checks

**Research date:** 2026-12-22  
**Protocol revision:** `2026-07-28`  
**Status:** Source-grounded architecture analysis plus pinned Python SDK tests. Exact-head hosted CI now verifies four in-process protocol controls and a separate two-process localhost proxy routing test. Authentication, durable application state and side-effect recovery remain outside the experiment.

## Engineering question

What must change when an MCP deployment moves from the `2025-11-25` session-oriented Streamable HTTP lifecycle to the `2026-07-28` stateless protocol, and which state and reliability properties remain the application's responsibility?

This matters to enterprise tool gateways behind load balancers: removing protocol sessions removes sticky-routing and shared-session-store requirements for modern requests, but does not make business operations, authorization, retries, or long-running work automatically stateless or idempotent.

## Verified protocol changes

The authoritative [2026-07-28 specification](https://modelcontextprotocol.io/specification/2026-07-28) defines self-contained requests. Each request carries protocol version and client capability metadata in the JSON-RPC message body's `_meta.io.modelcontextprotocol/*` fields; servers must not infer conversation or task identity from a connection. The revision removes the `initialize` handshake and `Mcp-Session-Id` from the modern wire protocol.

For Streamable HTTP, selected request metadata is mirrored into headers such as `MCP-Protocol-Version`, `Mcp-Method`, and, for named operations, `Mcp-Name`. The transport specification makes the message body the source of truth; implementations and gateways must apply the specified mismatch handling rather than treating header metadata as an independent authority. This distinction matters when proxies route or authorize from headers.

The official release announcement by David Soria Parra and Den Delimarsky, published 2026-07-28, describes the stateless core, multi-round-trip requests (MRTR), header-based routing, cacheable list results, and authorization hardening: [The 2026-07-28 Specification](https://blog.modelcontextprotocol.io/posts/2026-07-28/).

The protocol's statelessness is not application statelessness. State spanning requests must be represented by an explicit identifier passed on each request. Servers can therefore scale across workers without transport affinity while retaining durable application objects such as a workflow, cart, job, or approval handle.

## Reliability and migration implications

| Concern | Legacy session-oriented deployment | Modern stateless request contract | Required application control |
| --- | --- | --- | --- |
| Routing | Session affinity or shared session state may be required | Any worker can process a self-contained request | Validate request metadata and authorization on every worker |
| Application state | Often implicitly associated with a protocol session | Explicit handles travel as tool arguments | Persist, scope, authorize, expire and audit handles |
| Retry after lost response | Session/event replay behavior depends on transport and SDK | A broken in-flight response may require re-issuing the request | Idempotency keys and durable operation state for side effects |
| Server-to-client interaction | Held-open session/stream patterns | MRTR returns `input_required`; client retries with answers | Bind continuation to the original operation and validate answers |
| Notifications/subscriptions | Session-scoped mechanisms available | Some unsolicited/session-bound behavior is unavailable | Use supported request-scoped patterns or a separately designed event channel |
| Capability discovery | Initialization exchange | `server/discover` is available; request metadata is self-describing | Cache only according to protocol and deployment policy |

The official Go SDK lifecycle guide documents that the 2026-07-28 path removes SSE resumability and that an interrupted request must be re-issued with a new request ID. It also distinguishes in-memory event storage for testing from durable storage suitable for production: [Go SDK lifecycle and resumability](https://go.sdk.modelcontextprotocol.io/protocol/).

The official TypeScript SDK v2 serving guide distinguishes modern stateless requests from legacy sessionful deployments: [Sessions, state, and scaling](https://ts.sdk.modelcontextprotocol.io/v2/serving/sessions-state-scaling). The official Python deployment guide likewise describes load-balancing modern requests across workers and retaining sticky-session considerations for legacy clients: [Python SDK deployment](https://py.sdk.modelcontextprotocol.io/run/deploy/).

## Reproducible validation plan

The pinned `mcp==2.4.0` probe exercises two separately constructed ASGI workers, rejects `Mcp-Method`/body disagreement, rejects `MCP-Protocol-Version`/`_meta` disagreement, rejects a non-allowlisted Origin with HTTP 403, and accepts the configured loopback Origin. A second test starts two independent worker processes with `uvicorn==0.34.0` and routes successive real TCP POST requests through a local round-robin proxy. The hosted run verifies the process identities returned by each backend. This is a bounded localhost proxy fixture, not a production load balancer or security benchmark. The remaining matrix is a proposed acceptance plan:

1. **Version routing:** the probe verifies a `2026-07-28` request without `initialize` or `Mcp-Session-Id`, plus rejection when the protocol-version header and body metadata disagree. A full legacy `2025-11-25` client lifecycle remains untested.
2. **Cross-worker routing:** two independent worker processes now serve requests through a real localhost round-robin HTTP proxy; production load balancer behavior, concurrency under load and worker failure during a request remain untested.
3. **Application handle isolation:** create two synthetic workflow handles under different principals. Verify each handle is usable only by its authorized principal and that expiry/revocation is enforced regardless of worker.
4. **Lost-response retry:** inject a disconnect after a side-effecting tool commits but before the response reaches the client. Re-issue with the same application idempotency key and verify one durable effect and a stable operation result.
5. **MRTR continuation:** make a tool return `input_required`, supply a valid response, and verify continuation is bound to the same operation. Reject stale, cross-principal and replayed continuation material.
6. **Legacy boundary:** test that legacy session-dependent features are not silently assumed to work for modern stateless requests.

Record SDK package versions and hashes, protocol headers and bodies with synthetic data, worker routing, durable operation IDs, effect counts, latency, and all failure traces. Acceptance requires exact request/response evidence and negative authorization controls, not merely a successful happy-path call. The current probe's additional controls verify protocol-version mismatch (HTTP 400 / `HEADER_MISMATCH`) and invalid Origin (HTTP 403), alongside an allowlisted loopback-Origin success case.

Reproduce both probes after installing the pinned requirements:

```sh
python -m pip install -r experiments/mcp_stateless/requirements.txt
python experiments/mcp_stateless/test_stateless_workers.py
python experiments/mcp_stateless/test_two_process_proxy.py
```

The repository's exact-head hosted CI is the authoritative dependency-install and runtime evidence; a local pip attempt in the execution environment was blocked by package-index DNS resolution.

## Enterprise applicability and tradeoffs

- **Financial services:** explicit operation handles and idempotent retry are necessary for payment or ledger-adjacent tools; stateless transport does not provide transaction semantics.
- **Manufacturing and logistics:** worker-independent routing can simplify horizontal scaling, while durable job handles preserve long-running workflow continuity.
- **Public services:** per-request authorization and cross-worker handle isolation support auditable workflows without relying on process-local session state.

Stateless routing reduces affinity and session-store coupling, but increases the importance of explicit state design, per-request identity validation, idempotency, and durable operation tracking. MRTR also changes the interaction shape: clients must correctly resume a tool operation rather than assuming a server can retain an arbitrary bidirectional session.

## Limitations

- The two-process result is a single deterministic localhost round-robin test, not a load, failover, latency or production compatibility benchmark.
- SDKs may differ in release maturity and implementation details; pin exact versions before adopting.
- Stateless protocol requests do not guarantee durable application state, exactly-once side effects, authorization correctness, or successful retry.
- The legacy compatibility path remains relevant during migration; removing session infrastructure before validating all client versions can break existing deployments.
- No upstream issue or code change is proposed by this artifact.

## Primary references

1. Model Context Protocol, [2026-07-28 specification](https://modelcontextprotocol.io/specification/2026-07-28), authoritative protocol text.
2. Model Context Protocol, [transport overview and metadata rules](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/transports/index.mdx), including body-source-of-truth semantics.
3. David Soria Parra and Den Delimarsky, [The 2026-07-28 Specification](https://blog.modelcontextprotocol.io/posts/2026-07-28/), 2026-07-28, official release explanation.
4. Model Context Protocol Go SDK, [Lifecycle, resumability and stateless mode](https://go.sdk.modelcontextprotocol.io/protocol/), official SDK documentation; describes legacy and modern lifecycle behavior.
5. Model Context Protocol TypeScript SDK, [Sessions, state, and scaling](https://ts.sdk.modelcontextprotocol.io/v2/serving/sessions-state-scaling), official v2 serving guide.
6. Model Context Protocol Python SDK, [Deploy and scale](https://py.sdk.modelcontextprotocol.io/run/deploy/), official deployment guidance.

## Exact-head runtime evidence — 2026-12-22 08:08 UTC

Branch head `9e5185a466082965d665a570bd7141161e02328b` passed all three workflows:

- MCP SDK interoperability [51007211447](https://github.com/shai-ar/open-research/actions/runs/51007211447): pinned SDK and Uvicorn installation; all four in-process controls passed; the two-process proxy test started two spawned worker processes and returned `worker-a` then `worker-b` through alternating backend ports. The job log confirms `Ran 1 test ... OK` for the process test.
- Research [51007211398](https://github.com/shai-ar/open-research/actions/runs/51007211398): repository unittest discovery, execution-hook tests and rolling-ledger recomputation passed; scheduled discovery was skipped on the PR as expected.
- Workspace [51007211639](https://github.com/shai-ar/open-research/actions/runs/51007211639): workspace regression and both synchronization passes passed.

This proves the declared local two-process routing fixture only. It does not test authenticated principals, handle ownership, durable state, response loss, exactly-once side effects or external load balancer behavior.
