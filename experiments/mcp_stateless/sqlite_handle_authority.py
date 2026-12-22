"""SQLite-backed principal-bound handle authority reference adapter.

The database stores keyed token digests, not bearer tokens. Callers must supply
the same externally managed secret and an authenticated principal. SQLite
transactions serialize issue/revoke operations across independent connections;
this fixture does not provide distributed consensus or exactly-once effects.
"""
from __future__ import annotations

import hashlib
import hmac
import math
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Callable


class HandleDenied(PermissionError):
    """The handle is unknown, expired, revoked, or owned by another principal."""


def _ttl(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("ttl_seconds must be finite and positive")
    try:
        result = float(value)
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError("ttl_seconds must be finite and positive") from exc
    if not math.isfinite(result) or result <= 0:
        raise ValueError("ttl_seconds must be finite and positive")
    return result


class SQLiteHandleAuthority:
    """Durable single-host handle store, suitable for contract testing."""

    def __init__(
        self,
        path: str | Path,
        *,
        secret: bytes,
        clock: Callable[[], float] = time.time,
        token_factory: Callable[[], str] = lambda: secrets.token_urlsafe(32),
        busy_timeout_ms: int = 5000,
    ) -> None:
        if len(secret) < 32:
            raise ValueError("secret must contain at least 32 bytes")
        if isinstance(busy_timeout_ms, bool) or not isinstance(busy_timeout_ms, int) or busy_timeout_ms < 0:
            raise ValueError("busy_timeout_ms must be a non-negative integer")
        self.path = str(path)
        self._secret = secret
        self._clock = clock
        self._token_factory = token_factory
        self._busy_timeout_ms = busy_timeout_ms
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(
                """CREATE TABLE IF NOT EXISTS handles (
                    digest BLOB PRIMARY KEY,
                    principal TEXT NOT NULL,
                    resource TEXT NOT NULL,
                    expires_at REAL NOT NULL
                )"""
            )

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(
            self.path, timeout=self._busy_timeout_ms / 1000, isolation_level=None
        )
        db.execute(f"PRAGMA busy_timeout={self._busy_timeout_ms}")
        return db

    def _digest(self, token: str) -> bytes:
        return hmac.new(self._secret, token.encode("utf-8"), hashlib.sha256).digest()

    def _now(self) -> float:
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
        now = self._now()
        expires_at = now + _ttl(ttl_seconds)
        if not math.isfinite(expires_at):
            raise ValueError("expiry timestamp must be finite")
        if expires_at <= now:
            raise ValueError("ttl_seconds is below clock resolution")
        token = self._token_factory()
        if not isinstance(token, str) or not token:
            raise ValueError("token factory must return a non-empty string")
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO handles(digest, principal, resource, expires_at) VALUES (?, ?, ?, ?)",
                (self._digest(token), principal, resource, expires_at),
            )
            db.commit()
        except sqlite3.IntegrityError as exc:
            db.rollback()
            raise RuntimeError("token collision") from exc
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
        return token

    def resolve(self, *, token: str, principal: str) -> str:
        if not isinstance(token, str) or not token or not isinstance(principal, str) or not principal:
            raise HandleDenied("handle is not available")
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT principal, resource, expires_at FROM handles WHERE digest = ?",
                (self._digest(token),),
            ).fetchone()
            if row is None:
                db.commit()
                raise HandleDenied("handle is not available")
            owner, resource, expires_at = row
            if expires_at <= self._now():
                db.execute("DELETE FROM handles WHERE digest = ?", (self._digest(token),))
                db.commit()
                raise HandleDenied("handle is not available")
            if not hmac.compare_digest(owner.encode("utf-8"), principal.encode("utf-8")):
                db.commit()
                raise HandleDenied("handle is not available")
            db.commit()
            return resource
        except Exception:
            if db.in_transaction:
                db.rollback()
            raise
        finally:
            db.close()

    def revoke(self, *, token: str, principal: str) -> None:
        if not isinstance(token, str) or not token or not isinstance(principal, str) or not principal:
            raise HandleDenied("handle is not available")
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            digest = self._digest(token)
            row = db.execute(
                "SELECT principal, expires_at FROM handles WHERE digest = ?", (digest,)
            ).fetchone()
            if row is None:
                raise HandleDenied("handle is not available")
            owner, expires_at = row
            if expires_at <= self._now() or not hmac.compare_digest(owner.encode("utf-8"), principal.encode("utf-8")):
                raise HandleDenied("handle is not available")
            db.execute("DELETE FROM handles WHERE digest = ?", (digest,))
            db.commit()
        except Exception:
            if db.in_transaction:
                db.rollback()
            raise
        finally:
            db.close()
