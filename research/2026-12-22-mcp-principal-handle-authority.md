# Principal-bound application handles for stateless MCP requests

**Research date:** 2026-12-22  
**Status:** CPU-only in-memory reference contract; not durable storage or authentication.

## Problem

The 2026-07-28 MCP Streamable HTTP revision removes protocol session affinity for modern requests. That does not remove application state. A tool gateway that accepts a workflow, approval, job, or transaction handle must authorize that handle on every request, regardless of which worker receives it.

The existing [stateless transport experiment](2026-12-22-mcp-stateless-operational-contract.md) demonstrates worker-independent routing with two spawned processes. It does not test principal isolation or handle lifecycle. This artifact adds a small executable reference contract for those boundaries.

## Contract

`experiments/mcp_stateless/handle_authority.py` provides an in-memory authority with:

- Opaque random bearer tokens; only HMAC-SHA-256 digests are retained in the lookup map.
- An explicit principal binding on issue, resolve, and revoke.
- Expiry checked at every resolve/revoke operation.
- Owner-only revocation.
- A single generic denial message for unknown, expired, revoked, and cross-principal handles.
- A lock around mutable state and an injectable clock/token factory for deterministic tests.

The caller-supplied principal must already have been established by a trusted authentication layer. The authority does not parse credentials or establish identity.

## Reproduction and acceptance

Run with Python 3.12+ and the standard library only:

```sh
python experiments/mcp_stateless/test_handle_authority.py
```

The dedicated [MCP principal handle authority workflow](../.github/workflows/mcp-handle-authority.yml) runs the same five CPU-only tests. Acceptance requires:
1. Owner can resolve an issued handle.
2. A different principal cannot resolve or revoke it.
3. Unknown and cross-principal handles have indistinguishable public denial text.
4. Owner revocation prevents subsequent resolution.
5. Expiry is enforced at the exact deadline.
6. Empty identity/token, non-positive TTL, and undersized HMAC key fail closed.

The implementation uses an injected fake clock and deterministic token factory in tests; no sleeps, external services, credentials, or live side effects are involved.

## Limitations and production requirements

This is a process-local reference model only. It does not demonstrate cross-worker persistence, transactional revocation, crash recovery, concurrent distributed consistency, key rotation, token entropy certification, rate limiting, audit retention, or exactly-once tool effects. HMAC digest storage limits accidental plaintext retention but does not make a bearer token safe if leaked. The 32-byte key minimum is a configuration guard, not a key-management system.

A production design must use a durable transactional store, derive principal identity from verified credentials, scope resource access and revocation atomically, define expiry/clock-skew policy, rotate and protect keys, audit authorization decisions without logging bearer tokens, and test concurrent requests across independent workers. Lost-response retries still require a separate durable operation/idempotency record.

## Enterprise applicability

For financial services, an approval handle should be bound to the authenticated customer or operator and must not be reusable across tenants. For logistics, a long-running shipment workflow handle must remain usable across stateless workers while respecting tenant ownership and revocation. This prototype tests only the in-memory authorization boundary; it is not suitable for production use.

## Primary references

- Model Context Protocol, [2026-07-28 specification](https://modelcontextprotocol.io/specification/2026-07-28), protocol revision and stateless request contract.
- Model Context Protocol, [2026-07-28 transport specification](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http), per-request metadata and HTTP transport behavior.
- Model Context Protocol, [2026-07-28 changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog), session and transport changes.

These sources define protocol behavior; the principal-bound handle contract here is an application-level design proposal, not a protocol requirement or upstream implementation.
