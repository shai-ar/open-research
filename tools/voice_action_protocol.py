"""Deterministic authorization and idempotency protocol simulator.

This module never invokes external tools or performs external side effects.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from typing import Any


class ProtocolError(ValueError):
    """A proposed action violates the protocol's state or identity rules."""


def canonical_payload(payload: dict[str, Any]) -> str:
    if not isinstance(payload, dict) or not payload:
        raise ProtocolError("payload must be a non-empty object")
    try:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ProtocolError(f"payload is not canonical JSON: {exc}") from exc


def digest_payload(canonical: str) -> str:
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class Action:
    action_id: str
    payload_json: str
    digest: str
    revision: int = 1
    confirmed_digest: str | None = None
    confirmed_revision: int | None = None
    cancelled: bool = False
    committed_receipt: dict[str, Any] | None = None
    transitions: list[dict[str, Any]] = field(default_factory=list)


class ActionProtocol:
    """In-memory reference model for digest-bound confirmation and replay."""

    def __init__(self) -> None:
        self.actions: dict[str, Action] = {}
        self.idempotency: dict[str, tuple[str, str, int, dict[str, Any]]] = {}

    def _record(self, action: Action, event: str, **details: Any) -> dict[str, Any]:
        item = {
            "sequence": len(action.transitions) + 1,
            "action_id": action.action_id,
            "event": event,
            "revision": action.revision,
            "digest": action.digest,
            **details,
        }
        action.transitions.append(item)
        return dict(item)

    def prepare(self, action_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(action_id, str) or not action_id.strip():
            raise ProtocolError("action_id must be non-empty")
        encoded = canonical_payload(payload)
        digest = digest_payload(encoded)
        existing = self.actions.get(action_id)
        if existing:
            if existing.digest == digest and not existing.cancelled:
                return {"action_id": action_id, "revision": existing.revision,
                        "digest": existing.digest}
            raise ProtocolError("action_id already exists; use correct() for revisions")
        action = Action(action_id=action_id, payload_json=encoded, digest=digest)
        self.actions[action_id] = action
        self._record(action, "prepared")
        return {"action_id": action_id, "revision": action.revision, "digest": digest}

    def confirm(self, action_id: str, digest: str, revision: int) -> dict[str, Any]:
        action = self._get(action_id)
        self._ensure_open(action)
        if digest != action.digest or revision != action.revision:
            raise ProtocolError("confirmation does not match current proposal")
        action.confirmed_digest = digest
        action.confirmed_revision = revision
        return self._record(action, "confirmed")

    def correct(self, action_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        action = self._get(action_id)
        self._ensure_open(action)
        encoded = canonical_payload(payload)
        digest = digest_payload(encoded)
        if digest == action.digest:
            return {"action_id": action_id, "revision": action.revision,
                    "digest": action.digest, "unchanged": True}
        action.payload_json = encoded
        action.digest = digest
        action.revision += 1
        action.confirmed_digest = None
        action.confirmed_revision = None
        self._record(action, "corrected")
        return {"action_id": action_id, "revision": action.revision, "digest": digest}

    def commit(self, action_id: str, idempotency_key: str) -> dict[str, Any]:
        action = self._get(action_id)
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ProtocolError("idempotency_key must be non-empty")
        prior = self.idempotency.get(idempotency_key)
        if prior:
            prior_action, prior_digest, prior_revision, receipt = prior
            if (prior_action == action_id and prior_digest == action.digest
                    and prior_revision == action.revision):
                return dict(receipt)
            raise ProtocolError("idempotency key reused for a different action, payload, or revision")
        self._ensure_open(action)
        if (action.confirmed_digest != action.digest
                or action.confirmed_revision != action.revision):
            raise ProtocolError("current proposal has no matching confirmation")
        if action.committed_receipt is not None:
            raise ProtocolError("action already committed with another idempotency key")
        receipt_body = {
            "action_id": action_id,
            "revision": action.revision,
            "digest": action.digest,
            "idempotency_key": idempotency_key,
            "status": "committed",
        }
        receipt_id = hashlib.sha256(
            json.dumps(receipt_body, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        receipt = {**receipt_body, "receipt_id": receipt_id}
        action.committed_receipt = receipt
        action.transitions.append({"sequence": len(action.transitions) + 1,
                                   "action_id": action_id, "event": "committed",
                                   "revision": action.revision, "digest": action.digest,
                                   "receipt_id": receipt_id})
        self.idempotency[idempotency_key] = (
            action_id, action.digest, action.revision, receipt)
        return dict(receipt)

    def cancel(self, action_id: str) -> dict[str, Any]:
        action = self._get(action_id)
        if action.committed_receipt is not None:
            raise ProtocolError("committed action cannot be cancelled")
        if action.cancelled:
            return dict(action.transitions[-1])
        action.cancelled = True
        action.confirmed_digest = None
        action.confirmed_revision = None
        return self._record(action, "cancelled")

    def receipts(self, action_id: str) -> list[dict[str, Any]]:
        return [dict(item) for item in self._get(action_id).transitions]

    def _get(self, action_id: str) -> Action:
        try:
            return self.actions[action_id]
        except KeyError as exc:
            raise ProtocolError("unknown action") from exc

    @staticmethod
    def _ensure_open(action: Action) -> None:
        if action.cancelled:
            raise ProtocolError("action is cancelled")
        if action.committed_receipt is not None:
            raise ProtocolError("action is already committed")
