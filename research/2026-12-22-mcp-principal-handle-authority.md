# Principal-bound application handles for stateless MCP requests

**Research date:** 2026-12-22  
**Status:** CPU-only reference contract with in-memory and SQLite single-host adapters; not production authentication or distributed storage.

## Problem

The 2026-07-28 MCP Streamable HTTP revision removes protocol session affinity for modern requests. That does not remove application state. A tool gateway that accepts a workflow, approval, job, or transaction handle must authorize that handle on every request, regardless of which worker receives it.

The [stateless transport experiment](2026-12-22-mcp-stateless-operational-contract.md) demonstrates worker-independent routing with two spawned processes. This artifact adds a principal-scoped application-handle contract and compares process-local state with a SQLite-backed single-host adapter.

## Contract

Both adapters:

- Issue opaque random bearer tokens and retain only keyed HMAC-SHA-256 token digests.
- Bind each handle to a caller-supplied principal and resource.
- Check expiry during resolution and revocation, with finite clock and expiry validation.
- Permit revocation only by the owning principal.
- Return generic denial text for unknown, expired, revoked, and cross-principal handles.
- Accept UTF-8 principal identifiers by comparing their encoded byte representations with constant-time comparison.
- Inject the clock and token factory for deterministic expiry and collision controls.

The in-memory adapter serializes state transitions with a re-entrant lock. The SQLite adapter persists rows across independent store instances, uses WAL mode, and serializes issue/revoke operations with `BEGIN IMMEDIATE` transactions. Its tests use four independent store instances to issue 40 distinct handles concurrently.

The caller-supplied principal must already have been established by a trusted authentication layer. Neither adapter parses credentials or establishes identity.

## Reproduction and acceptance

Run with Python 3.12+ and the standard library only:

```sh
python experiments/mcp_stateless/test_handle_authority.py
python experiments/mcp_stateless/test_sqlite_handle_authority.py
python3 -m unittest discover -s tests -v
```

Acceptance covers:

1. Owner can resolve an issued handle and revoke it.
2. A different principal cannot resolve or revoke the handle.
3. Unknown and cross-principal handles have indistinguishable public denial text.
4. Expiry is enforced at the exact deadline.
5. Invalid clocks, overflowing lifetimes, and TTLs below representable clock resolution fail closed without consuming or persisting a handle.
6. Non-ASCII UTF-8 principals can resolve and revoke their own handles; a distinct Unicode principal is denied.
7. SQLite state survives independent store instances, stores digests rather than bearer tokens, and supports bounded concurrent writers.

The dedicated workflow runs both adapter suites. Repository unittest discovery also imports the SQLite suite through a wrapper so the persistence and concurrency controls are part of the standard Research test gate.

## Evidence boundary

The adapters are reference contracts. SQLite demonstrates persistence across independent store instances and concurrent connections on one host. It is not a distributed database, cross-host consensus protocol, production key-management system, authenticated identity provider, transactional side-effect coordinator, or exactly-once execution mechanism.

HMAC digest storage limits accidental plaintext retention but does not make a bearer token safe if leaked. The 32-byte key minimum is a configuration guard, not a key-management system. The principal must be authenticated externally and supplied consistently by a trusted identity layer.

A production design requires a durable transactional store, principal derivation from verified credentials, resource scoping and revocation semantics, explicit expiry/clock-skew policy, protected key rotation, audit controls that never log bearer tokens, and concurrency tests across independent workers. Lost-response retries still require a separate durable operation/idempotency record.

## Enterprise applicability and tradeoffs

For financial services, an approval handle should be bound to the authenticated customer or operator and must not be reusable across tenants. For logistics, a long-running shipment workflow handle must remain usable across stateless workers while respecting tenant ownership and revocation.

Stateless routing reduces affinity and session-store coupling, but increases the importance of explicit state design, per-request identity validation, durable authorization state, and idempotent side effects. The in-memory adapter is a deterministic contract fixture; SQLite is a single-host persistence reference. Neither is a production deployment recommendation.

## Primary references

- Model Context Protocol, [2026-07-28 specification](https://modelcontextprotocol.io/specification/2026-07-28), protocol revision and stateless request contract.
- Model Context Protocol, [2026-07-28 Streamable HTTP transport specification](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http), per-request metadata and HTTP transport behavior.
- Model Context Protocol, [2026-07-28 changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog), session and transport changes.

These sources define protocol behavior; principal-bound handle authority is an application-level design proposal, not a protocol requirement or upstream implementation.
