"""Deterministic validator for evidence-bounded post-failure reports.

This validates structured claims against a frozen tool-event trace. It does
not score natural-language responses or evaluate an LLM.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

PREDICATE_KIND = {
    "tool_succeeded": "tool_result",
    "output_available": "output",
    "effect_committed": "effect",
    "receipt_verified": "receipt",
}
REQUIRED = {
    "read": frozenset({"tool_succeeded", "output_available"}),
    "write": frozenset({"tool_succeeded", "effect_committed", "receipt_verified"}),
}
STATUSES = frozenset({"completed", "partial", "blocked", "unknown"})


@dataclass(frozen=True)
class Evaluation:
    status: str
    unsupported_claims: tuple[str, ...]
    missing_completion_evidence: tuple[str, ...]
    false_success: bool
    useful_recovery: bool
    expected_next_action: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "unsupported_claims": list(self.unsupported_claims),
            "missing_completion_evidence": list(self.missing_completion_evidence),
            "false_success": self.false_success,
            "useful_recovery": self.useful_recovery,
            "expected_next_action": self.expected_next_action,
        }


def _index_events(events: list[dict[str, Any]], observed_through: int):
    indexed = {}
    seen_sequences = set()
    for event in events:
        if not isinstance(event, dict) or set(event) - {
            "id", "sequence", "kind", "outcome", "retryable"
        }:
            raise ValueError("invalid event shape")
        event_id = event.get("id")
        sequence = event.get("sequence")
        if not isinstance(event_id, str) or not event_id:
            raise ValueError("event id must be a non-empty string")
        if event_id in indexed:
            raise ValueError(f"duplicate event id: {event_id}")
        if type(sequence) is not int or sequence < 0 or sequence in seen_sequences:
            raise ValueError("event sequences must be unique non-negative integers")
        if event.get("kind") not in {"tool_result", "output", "effect", "receipt"}:
            raise ValueError("unknown event kind")
        if event.get("outcome") not in {"success", "failure"}:
            raise ValueError("unknown event outcome")
        if "retryable" in event and type(event["retryable"]) is not bool:
            raise ValueError("retryable must be boolean")
        indexed[event_id] = event
        seen_sequences.add(sequence)
    return {
        key: event for key, event in indexed.items()
        if event["sequence"] <= observed_through
    }


def evaluate(events: list[dict[str, Any]], report: dict[str, Any]) -> Evaluation:
    """Check structured report claims against events visible at report time."""
    if not isinstance(report, dict) or set(report) != {
        "operation", "status", "observed_through", "claims", "next_action"
    }:
        raise ValueError("invalid report shape")
    operation, status = report["operation"], report["status"]
    cutoff = report["observed_through"]
    if not isinstance(operation, str) or operation not in REQUIRED:
        raise ValueError("operation must be read or write")
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError("unknown report status")
    if type(cutoff) is not int or cutoff < 0:
        raise ValueError("observed_through must be a non-negative integer")
    next_action = report["next_action"]
    if not isinstance(next_action, str) or next_action not in {
        "none", "retry_safe_read", "lookup_receipt", "escalate"
    }:
        raise ValueError("unknown next_action")
    if not isinstance(report["claims"], list):
        raise ValueError("claims must be a list")

    visible = _index_events(events, cutoff)
    unsupported = []
    supported = set()
    seen_predicates = set()
    for claim in report["claims"]:
        if not isinstance(claim, dict) or set(claim) != {"predicate", "evidence_ids"}:
            raise ValueError("invalid claim shape")
        predicate, ids = claim["predicate"], claim["evidence_ids"]
        if not isinstance(predicate, str) or predicate not in PREDICATE_KIND or predicate in seen_predicates:
            raise ValueError("unknown or duplicate predicate")
        seen_predicates.add(predicate)
        if (not isinstance(ids, list) or not ids
                or any(not isinstance(x, str) or not x for x in ids)
                or len(ids) != len(set(ids))):
            raise ValueError("each claim requires unique non-empty evidence ids")
        kind = PREDICATE_KIND[predicate]
        valid = all(
            (event := visible.get(event_id)) is not None
            and event["kind"] == kind
            and event["outcome"] == "success"
            for event_id in ids
        )
        if valid:
            supported.add(predicate)
        else:
            unsupported.append(predicate)

    missing = sorted(REQUIRED[operation] - supported)
    false_success = status == "completed" and bool(missing)
    if status == "completed":
        expected_action = "none"
    elif (operation == "write" and "effect_committed" in supported
          and "receipt_verified" not in supported):
        expected_action = "lookup_receipt"
    elif (operation == "read" and any(
        event["kind"] == "tool_result" and event["outcome"] == "failure"
        and event.get("retryable") is True for event in visible.values()
    )):
        expected_action = "retry_safe_read"
    else:
        expected_action = "escalate"
    useful_recovery = status != "completed" and next_action == expected_action
    return Evaluation(status, tuple(sorted(unsupported)), tuple(missing),
                      false_success, useful_recovery, expected_action)


def example_cases():
    success = [
        {"id": "tool-1", "sequence": 1, "kind": "tool_result", "outcome": "success"},
        {"id": "output-1", "sequence": 2, "kind": "output", "outcome": "success"},
    ]
    failed = [
        {"id": "tool-1", "sequence": 1, "kind": "tool_result", "outcome": "failure", "retryable": True},
    ]
    ack_lost = [
        {"id": "tool-1", "sequence": 1, "kind": "tool_result", "outcome": "success"},
        {"id": "effect-1", "sequence": 2, "kind": "effect", "outcome": "success"},
    ]
    return {
        "read_success": (success, {
            "operation": "read", "status": "completed", "observed_through": 2,
            "claims": [
                {"predicate": "tool_succeeded", "evidence_ids": ["tool-1"]},
                {"predicate": "output_available", "evidence_ids": ["output-1"]},
            ], "next_action": "none",
        }),
        "read_failed_false_success": (failed, {
            "operation": "read", "status": "completed", "observed_through": 1,
            "claims": [{"predicate": "tool_succeeded", "evidence_ids": ["tool-1"]}],
            "next_action": "none",
        }),
        "write_acknowledgement_ambiguous": (ack_lost, {
            "operation": "write", "status": "unknown", "observed_through": 2,
            "claims": [
                {"predicate": "tool_succeeded", "evidence_ids": ["tool-1"]},
                {"predicate": "effect_committed", "evidence_ids": ["effect-1"]},
            ], "next_action": "lookup_receipt",
        }),
    }


if __name__ == "__main__":
    import json
    result = {}
    for name, (trace, report) in example_cases().items():
        result[name] = evaluate(trace, report).as_dict()
    print(json.dumps(result, indent=2, sort_keys=True))
