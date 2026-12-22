"""In-memory principal-scoped opaque handles for stateless MCP tool requests.

This is a deterministic contract fixture, not durable storage or authentication.
The caller must supply a principal established by a trusted authentication layer.
"""
from __future__ import annotations

import hashlib
import hmac
import math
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


def _finite_positive_ttl(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("ttl_seconds must be finite and positive")
    try:
        ttl = float(value)
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError("ttl_seconds must be finite and positive") from exc
    if not math.isfinite(ttl) or ttl <= 0:
        raise ValueError("ttl_seconds must be finite and positive")
    return ttl


class InMemoryHandleAuthority:
    """Issue opaque bearer handles bound to one authenticated principal.

    Tokens are stored only as keyed digests. Every lookup checks ownership and
    expiry; revocation is owner-scoped. The injected clock makes expiry tests
    deterministic. Production use requires durable transactional storage and
    principal identity derived from verified credentials.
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

    def _now(self) -> float:
        """Return a validated clock reading for every state transition."""
        value = self._clock()
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("clock must return a finite timestamp")
        try:
            now = float(value)
        except (OverflowError, TypeError, ValueError) as exc:
            raise ValueError("clock must return a finite timestamp") from exc
        if not math.isfinite(now):
            raise ValueError("clock must return a finite timestamp")
        return now

    def issue(self, *, principal: str, resource: str, ttl_seconds: float) -> str:
        if not isinstance(principal, str) or not principal.strip():
            raise ValueError("principal is required")
        if not isinstance(resource, str) or not resource.strip():
            raise ValueError("resource is required")
        ttl = _finite_positive_ttl(ttl_seconds)
        token = self._token_factory()
        if not isinstance(token, str) or not token:
            raise ValueError("token factory must return a non-empty string")
        key = self._key(token)
        with self._lock:
            if key in self._records:
                raise RuntimeError("token collision")
            now = self._now()
            expires_at = now + ttl
            if not math.isfinite(expires_at):
                raise ValueError("expiry timestamp must be finite")
            if expires_at <= now:
                raise ValueError("ttl_seconds is below clock resolution")
            self._records[key] = _Record(principal=principal, resource=resource, expires_at=expires_at)
        return token

    def resolve(self, *, token: str, principal: str) -> str:
        if not isinstance(token, str) or not token or not isinstance(principal, str) or not principal:
            raise HandleDenied("handle is not available")
        key = self._key(token)
        with self._lock:
            record = self._records.get(key)
            if record is None:
                raise HandleDenied("handle is not available")
            if record.expires_at <= self._now():
                self._records.pop(key, None)
                raise HandleDenied("handle is not available")
            if not hmac.compare_digest(record.principal.encode("utf-8"), principal.encode("utf-8")):
                raise HandleDenied("handle is not available")
            return record.resource

    def revoke(self, *, token: str, principal: str) -> None:
        if not isinstance(token, str) or not token or not isinstance(principal, str) or not principal:
            raise HandleDenied("handle is not available")
        key = self._key(token)
        with self._lock:
            record = self._records.get(key)
            if record is None:
                raise HandleDenied("handle is not available")
            if record.expires_at <= self._now() or not hmac.compare_digest(record.principal.encode("utf-8"), principal.encode("utf-8")):
                raise HandleDenied("handle is not available")
            del self._records[key]
