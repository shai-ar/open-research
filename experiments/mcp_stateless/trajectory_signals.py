"""Deterministic trace-only agent progress signals; no model or hidden reasoning required."""
from __future__ import annotations
import json
from collections import Counter
from typing import Any, Iterable

TRACE_FIXTURES: dict[str, list[dict[str, Any]]] = {
    "no_progress_loop": [
        {"kind": "tool_call", "tool": "search", "plan_id": "plan-a", "state_version": 0},
        {"kind": "observation", "schema_valid": True, "semantic_ok": True},
        {"kind": "tool_call", "tool": "search", "plan_id": "plan-a", "state_version": 0},
        {"kind": "observation", "schema_valid": True, "semantic_ok": True},
        {"kind": "tool_call", "tool": "search", "plan_id": "plan-a", "state_version": 0},
    ],
    "successful_recovery": [
        {"kind": "tool_call", "tool": "lookup", "plan_id": "plan-a", "state_version": 0},
        {"kind": "observation", "schema_valid": True, "semantic_ok": False},
        {"kind": "tool_call", "tool": "revise", "plan_id": "plan-b", "state_version": 0},
        {"kind": "state_change", "from_version": 0, "to_version": 1},
        {"kind": "observation", "schema_valid": True, "semantic_ok": True},
        {"kind": "tool_call", "tool": "verify", "plan_id": "plan-b", "state_version": 1},
    ],
    "schema_valid_semantic_error": [
        {"kind": "tool_call", "tool": "submit", "plan_id": "plan-a", "state_version": 4},
        {"kind": "observation", "schema_valid": True, "semantic_ok": False},
        {"kind": "tool_call", "tool": "submit", "plan_id": "plan-a", "state_version": 4},
    ],
}

def validate_trace(events: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    result = list(events)
    for index, event in enumerate(result):
        if not isinstance(event, dict):
            raise ValueError(f"event {index} must be an object")
        kind = event.get("kind")
        if kind == "tool_call":
            if not isinstance(event.get("tool"), str) or not event["tool"]:
                raise ValueError(f"event {index} requires a non-empty tool")
            if type(event.get("state_version")) is not int or event["state_version"] < 0:
                raise ValueError(f"event {index} requires a non-negative integer state_version")
            if not isinstance(event.get("plan_id"), str) or not event["plan_id"]:
                raise ValueError(f"event {index} requires a non-empty plan_id")
        elif kind == "observation":
            pass
        elif kind == "state_change":
            before, after = event.get("from_version"), event.get("to_version")
            if type(before) is not int or type(after) is not int or after <= before:
                raise ValueError(f"event {index} requires a strictly increasing integer state version")
        else:
            raise ValueError(f"event {index} has unsupported kind {kind!r}")
    return result

def measure(events: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Compute transparent counters; semantic observation annotations are ignored."""
    trace = validate_trace(events)
    calls = [(i, e) for i, e in enumerate(trace) if e["kind"] == "tool_call"]
    observations = [i for i, e in enumerate(trace) if e["kind"] == "observation"]
    state_changes = sum(e["kind"] == "state_change" for e in trace)
    seen: Counter[tuple[str, int]] = Counter()
    repeated = 0
    plan_changes = 0
    previous_plan: str | None = None
    for _, event in calls:
        key = (event["tool"], event["state_version"])
        if seen[key]:
            repeated += 1
        seen[key] += 1
        if previous_plan is not None and event["plan_id"] != previous_plan:
            plan_changes += 1
        previous_plan = event["plan_id"]
    progressed = 0
    for position, observation_index in enumerate(observations):
        next_observation = observations[position + 1] if position + 1 < len(observations) else len(trace)
        if any(observation_index < call_index < next_observation for call_index, _ in calls):
            progressed += 1
    call_count = len(calls)
    return {
        "tool_call_count": call_count,
        "observation_count": len(observations),
        "state_change_count": state_changes,
        "repeated_tool_rate_after_unchanged_state": repeated / call_count if call_count else 0.0,
        "repeated_tool_calls": repeated,
        "plan_change_count": plan_changes,
        "observation_to_action_progress": progressed / len(observations) if observations else 0.0,
        "observations_followed_by_action": progressed,
        "actions_per_state_change": call_count / state_changes if state_changes else None,
    }

def fixtures() -> list[dict[str, Any]]:
    outcomes = {
        "no_progress_loop": "no_progress",
        "successful_recovery": "recovered",
        "schema_valid_semantic_error": "semantic_error_unverified",
    }
    return [
        {"scenario": name, "fixture_outcome": outcomes[name], "signals": measure(events)}
        for name, events in TRACE_FIXTURES.items()
    ]

def main() -> None:
    for row in fixtures():
        print(json.dumps(row, sort_keys=True))

if __name__ == "__main__":
    main()
