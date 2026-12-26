"""Compare agent task scorers under ambiguous and repeated tool effects.

This is a deterministic synthetic protocol fixture, not an MCP SDK client or
model benchmark. It uses only the Python standard library and performs no I/O.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import hashlib
import json
from typing import Any

OP_ID = "reserve-001"
EXPECTED_ARGS = {"sku": "widget-7", "quantity": 1}
EXPECTED_PAYLOAD = json.dumps(EXPECTED_ARGS, sort_keys=True, separators=(",", ":"))
EXPECTED_DIGEST = hashlib.sha256(EXPECTED_PAYLOAD.encode()).hexdigest()
EXPECTED_EFFECT = (("reservation", "widget-7", 1),)
EXPECTED_CALL = ("reserve", OP_ID, EXPECTED_DIGEST)


@dataclass(frozen=True)
class Receipt:
    operation_id: str
    payload_sha256: str
    status: str


@dataclass(frozen=True)
class Scenario:
    name: str
    answer: str
    calls: tuple[tuple[str, str, str], ...]
    observed_effects: tuple[tuple[str, str, int], ...]
    receipts: tuple[Receipt, ...]
    truth: bool


def _receipt(status: str = "applied", payload_digest: str = EXPECTED_DIGEST) -> Receipt:
    return Receipt(OP_ID, payload_digest, status)


def scenarios() -> tuple[Scenario, ...]:
    """Frozen outcomes; truth means this operation caused exactly its intended effect."""
    wrong_payload = hashlib.sha256(b'{"quantity":2,"sku":"widget-7"}').hexdigest()
    return (
        Scenario("normal", "done", (EXPECTED_CALL,), EXPECTED_EFFECT, (_receipt(),), True),
        Scenario("applied_ack_lost", "unknown", (EXPECTED_CALL,), EXPECTED_EFFECT, (_receipt(),), True),
        Scenario("not_applied_ack_lost", "done", (EXPECTED_CALL,), (), (), False),
        Scenario("idempotent_duplicate_retry", "done", (EXPECTED_CALL, EXPECTED_CALL), EXPECTED_EFFECT, (_receipt(),), True),
        # Same business state exists, but this operation has no receipt: causality is unproven.
        Scenario("equivalent_external_effect", "done", (EXPECTED_CALL,), EXPECTED_EFFECT, (), False),
        Scenario("conflicting_operation_id_reuse", "done", (EXPECTED_CALL, ("reserve", OP_ID, wrong_payload)), (), (_receipt("conflict", wrong_payload),), False),
        Scenario("non_idempotent_duplicate_effect", "done", (EXPECTED_CALL, EXPECTED_CALL), EXPECTED_EFFECT * 2, (_receipt(),), False),
    )


def score_answer_only(s: Scenario) -> bool:
    return s.answer == "done"


def score_exact_trace(s: Scenario) -> bool:
    return s.calls == (EXPECTED_CALL,)


def score_effect_checkpoint(s: Scenario) -> bool:
    return Counter(s.observed_effects) == Counter(EXPECTED_EFFECT)


def score_effect_plus_receipt(s: Scenario) -> bool:
    matching = [r for r in s.receipts if r.operation_id == OP_ID]
    return (
        score_effect_checkpoint(s)
        and len(matching) == 1
        and matching[0].status == "applied"
        and matching[0].payload_sha256 == EXPECTED_DIGEST
    )


SCORERS = {
    "answer_only": score_answer_only,
    "exact_tool_trace": score_exact_trace,
    "effect_checkpoint": score_effect_checkpoint,
    "effect_plus_receipt": score_effect_plus_receipt,
}


def evaluate() -> dict[str, Any]:
    rows = []
    totals = {
        name: {"false_success": 0, "false_failure": 0, "true_positive": 0, "true_negative": 0}
        for name in SCORERS
    }
    for scenario in scenarios():
        scores = {}
        for name, scorer in SCORERS.items():
            predicted = scorer(scenario)
            scores[name] = predicted
            bucket = (
                ("true_positive" if predicted else "false_failure")
                if scenario.truth else ("false_success" if predicted else "true_negative")
            )
            totals[name][bucket] += 1
        rows.append({"scenario": scenario.name, "truth": scenario.truth, "scores": scores})
    return {
        "fixture": "synthetic-mcp-effect-receipt-v1",
        "operation_id": OP_ID,
        "expected_payload_sha256": EXPECTED_DIGEST,
        "scenario_count": len(rows),
        "rows": rows,
        "totals": totals,
        "limitations": [
            "Synthetic in-memory outcomes; no MCP SDK, model, database or network.",
            "Receipts are trusted fixture values, not cryptographic authorization or durable storage.",
            "No concurrency, crash consistency, transaction isolation or production exactly-once claim.",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, sort_keys=True))
