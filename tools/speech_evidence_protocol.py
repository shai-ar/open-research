"""Bind tool-action authorization to versioned speech evidence.

The module operates only on synthetic transcript events and an in-memory
reference action protocol. It never accesses audio, networks, or external tools.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, Iterable

from tools.voice_action_protocol import ActionProtocol, ProtocolError


@dataclass(frozen=True)
class TranscriptSegment:
    stream_id: str
    segment_id: str
    revision: int
    text: str
    speaker_id: str
    language: str
    start_ms: int
    end_ms: int
    final: bool


@dataclass(frozen=True)
class EvidenceRef:
    stream_id: str
    segment_id: str
    revision: int
    start_char: int
    end_char: int
    quoted_text: str


class TranscriptLedger:
    """Versioned transcript view; same-revision mutations are rejected."""

    def __init__(self) -> None:
        self._segments: dict[tuple[str, str], TranscriptSegment] = {}

    def upsert(self, segment: TranscriptSegment) -> TranscriptSegment:
        if (not isinstance(segment.stream_id, str) or not segment.stream_id
                or not isinstance(segment.segment_id, str) or not segment.segment_id):
            raise ProtocolError("stream_id and segment_id must be non-empty strings")
        if type(segment.revision) is not int or segment.revision < 1:
            raise ProtocolError("revision must be a positive integer")
        if not isinstance(segment.text, str) or not segment.text:
            raise ProtocolError("segment text must be non-empty")
        if (not isinstance(segment.speaker_id, str) or not segment.speaker_id
                or not isinstance(segment.language, str) or not segment.language):
            raise ProtocolError("speaker_id and language must be non-empty strings")
        if (type(segment.start_ms) is not int or type(segment.end_ms) is not int
                or segment.start_ms < 0 or segment.end_ms <= segment.start_ms):
            raise ProtocolError("invalid segment time range")
        if type(segment.final) is not bool:
            raise ProtocolError("final must be boolean")
        key = (segment.stream_id, segment.segment_id)
        previous = self._segments.get(key)
        if previous:
            if segment.revision < previous.revision:
                raise ProtocolError("stale transcript revision")
            if segment.revision == previous.revision:
                if segment == previous:
                    return previous
                raise ProtocolError("same transcript revision has conflicting content")
        self._segments[key] = segment
        return segment

    def capture(self, stream_id: str, segment_id: str,
                start_char: int, end_char: int) -> EvidenceRef:
        segment = self._get(stream_id, segment_id)
        if (type(start_char) is not int or type(end_char) is not int
                or start_char < 0 or end_char <= start_char
                or end_char > len(segment.text)):
            raise ProtocolError("evidence span is outside transcript segment")
        return EvidenceRef(stream_id, segment_id, segment.revision,
                           start_char, end_char, segment.text[start_char:end_char])

    def validate(self, refs: Iterable[EvidenceRef], *, require_final: bool) -> str:
        refs = tuple(refs)
        if not refs:
            raise ProtocolError("at least one speech evidence reference is required")
        identities = set()
        rows = []
        for ref in refs:
            if not isinstance(ref, EvidenceRef):
                raise ProtocolError("evidence reference has an invalid type")
            if (not isinstance(ref.stream_id, str) or not ref.stream_id
                    or not isinstance(ref.segment_id, str) or not ref.segment_id
                    or type(ref.revision) is not int or ref.revision < 1
                    or type(ref.start_char) is not int or type(ref.end_char) is not int
                    or not isinstance(ref.quoted_text, str)):
                raise ProtocolError("evidence reference fields are invalid")
            key = (ref.stream_id, ref.segment_id, ref.start_char, ref.end_char)
            if key in identities:
                raise ProtocolError("duplicate speech evidence reference")
            identities.add(key)
            segment = self._get(ref.stream_id, ref.segment_id)
            if ref.revision != segment.revision:
                raise ProtocolError("speech evidence revision is stale")
            if (ref.start_char < 0 or ref.end_char <= ref.start_char
                    or ref.end_char > len(segment.text)
                    or segment.text[ref.start_char:ref.end_char] != ref.quoted_text):
                raise ProtocolError("speech evidence span no longer matches transcript")
            if require_final and not segment.final:
                raise ProtocolError("speech evidence is provisional, not final")
            rows.append({
                "stream_id": segment.stream_id,
                "segment_id": segment.segment_id,
                "revision": segment.revision,
                "start_char": ref.start_char,
                "end_char": ref.end_char,
                "quoted_text": ref.quoted_text,
                "speaker_id": segment.speaker_id,
                "language": segment.language,
                "start_ms": segment.start_ms,
                "end_ms": segment.end_ms,
                "final": segment.final,
            })
        rows.sort(key=lambda row: (row["stream_id"], row["segment_id"],
                                   row["start_char"], row["end_char"]))
        encoded = json.dumps(rows, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def _get(self, stream_id: str, segment_id: str) -> TranscriptSegment:
        try:
            return self._segments[(stream_id, segment_id)]
        except KeyError as exc:
            raise ProtocolError("unknown transcript segment") from exc


class SpeechEvidenceActionProtocol:
    """Action protocol whose authorization is bound to versioned transcript spans."""

    def __init__(self, ledger: TranscriptLedger | None = None) -> None:
        self.ledger = ledger or TranscriptLedger()
        self.actions = ActionProtocol()
        self._evidence: dict[str, tuple[EvidenceRef, ...]] = {}

    def prepare(self, action_id: str, payload: dict[str, Any],
                refs: Iterable[EvidenceRef]) -> dict[str, Any]:
        refs = tuple(refs)
        evidence_digest = self.ledger.validate(refs, require_final=False)
        combined = {"action": payload, "speech_evidence_digest": evidence_digest}
        result = self.actions.prepare(action_id, combined)
        self._evidence[action_id] = refs
        return {**result, "evidence_digest": evidence_digest}

    def correct(self, action_id: str, payload: dict[str, Any],
                refs: Iterable[EvidenceRef]) -> dict[str, Any]:
        refs = tuple(refs)
        evidence_digest = self.ledger.validate(refs, require_final=False)
        combined = {"action": payload, "speech_evidence_digest": evidence_digest}
        result = self.actions.correct(action_id, combined)
        self._evidence[action_id] = refs
        return {**result, "evidence_digest": evidence_digest}

    def confirm(self, action_id: str, proposal_digest: str,
                proposal_revision: int) -> dict[str, Any]:
        refs = self._get_refs(action_id)
        self.ledger.validate(refs, require_final=True)
        return self.actions.confirm(action_id, proposal_digest, proposal_revision)

    def commit(self, action_id: str, idempotency_key: str) -> dict[str, Any]:
        refs = self._get_refs(action_id)
        evidence_digest = self.ledger.validate(refs, require_final=True)
        receipt = self.actions.commit(action_id, idempotency_key)
        return {**receipt, "evidence_digest": evidence_digest}

    def _get_refs(self, action_id: str) -> tuple[EvidenceRef, ...]:
        try:
            return self._evidence[action_id]
        except KeyError as exc:
            raise ProtocolError("unknown speech-backed action") from exc
