"""In-memory principal-scoped opaque handles for stateless MCP tool requests.

This is a deterministic contract fixture, not durable storage or authentication.
The caller must supply a principal established by a trusted authentication layer.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Callable


class HandleDenied(PermissionError):
    """The handle is unknown, expired, revoked, or owned by another principal."""


@dataclass(frozen=True)
class _Record:
    principal: str
    resource: str
    expires_at: float


class InMemoryHandleAuthority:
    """Issue opaque bearer handles that are bound to one authenticated principal.

    Tokens are stored only as keyed digests. Every lookup checks ownership and
    expiry; revocation is owner-scoped. The injected clock makes expiry tests
    deterministic. A production implementation needs durable, transactional
    storage and must derive principal identity from verified credentials.
    """

    def __init__(
        self,
        *,
        secret: bytes,
        clock: Callable[[], float] = time.time,
        token_factory: Callable[[], str] = lambda: secrets.token_urlsafe(32),
    ) -> None:
        if len(secret) < 32:
            raise ValueError("secret must contain at least 32 bytes")
        self._secret = secret
        self._clock = clock
        self._token_factory = token_factory
        self._records: dict[bytes, _Record] = {}
        self._lock = threading.RLock()

    def _key(self, token: str) -> bytes:
        return hmac.new(self._secret, token.encode("utf-8"), hashlib.sha256).digest()

    def issue(self, *, principal: str, resource: str, ttl_seconds: float) -> str:
        if not principal or not resource:
            raise ValueError("principal and resource are required")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        token = self._token_factory()
        if not token:
            raise ValueError("token factory returned an empty token")
        key = self._key(token)
        with self._lock:
            if key in self._records:
                raise RuntimeError("token collision")
            self._records[key] = _Record(
                principal=principal,
                resource=resource,
                expires_at=self._clock() + ttl_seconds,
            )
        return token

    def resolve(self, *, token: str, principal: str) -> str:
        if not token or not principal:
            raise HandleDenied("handle is not available")
        key = self._key(token)
        with self._lock:
            record = self._records.get(key)
            if record is None or record.expires_at <= self._clock():
                self._records.pop(key, None)
                raise HandleDenied("handle is not available")
            if not hmac.compare_digest(record.principal, principal):
                raise HandleDenied("handle is not available")
            return record.resource

    def revoke(self, *, token: str, principal: str) -> None:
        if not token or not principal:
            raise HandleDenied("handle is not available")
        key = self._key(token)
        with self._lock:
            record = self._records.get(key)
            if (
                record is None
                or record.expires_at <= self._clock()
                or not hmac.compare_digest(record.principal, principal)
            ):
                raise HandleDenied("handle is not available")
            del self._records[key]
