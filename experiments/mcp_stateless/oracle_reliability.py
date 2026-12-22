"""Deterministic CPU experiment separating semantic verification from MCP transport."""
from __future__ import annotations
import json
import random
from typing import Any, Iterable

ARMS = ("no_oracle", "oracle_blind_retry", "oracle_typed_feedback", "oracle_lost_ack_replay")
DEFAULT_SEED = 20261222
DEFAULT_TRIALS = 100

def scenarios(seed: int = DEFAULT_SEED, trials: int = DEFAULT_TRIALS):
    if type(seed) is not int or type(trials) is not int or trials < 1:
        raise ValueError("seed must be an integer and trials must be positive")
    rng = random.Random(seed)
    corrupted = set(rng.sample(range(trials), k=trials // 5))
    return [
        {"operation_id": f"operation-{i}", "expected": f"approved:{i}",
         "first_result": f"approved:{i}" if i not in corrupted else f"approved:{i}:wrong"}
        for i in range(trials)
    ]

def schema_valid(payload: dict[str, Any]) -> bool:
    return set(payload) == {"result"} and isinstance(payload["result"], str)

def execute(arm: str, case: dict[str, str], oracle_available: bool = True):
    if arm not in ARMS:
        raise ValueError(f"unknown arm: {arm}")
    effects: dict[str, str] = {}
    effect_count = 0
    retries = 0
    candidate = case["first_result"]
    assert schema_valid({"result": candidate})
    def verify(value: str) -> bool:
        return oracle_available and value == case["expected"]
    def commit(value: str):
        nonlocal effect_count
        if case["operation_id"] in effects:
            return effects[case["operation_id"]]
        effects[case["operation_id"]] = value
        effect_count += 1
        return value
    committed = replayed = False
    if arm == "no_oracle":
        commit(candidate)
        committed = True
    elif arm == "oracle_blind_retry":
        if verify(candidate):
            commit(candidate)
            committed = True
        else:
            retries += 1
            # A blind retry has no new evidence and returns the same fixture value.
            if verify(candidate):
                commit(candidate)
                committed = True
    else:
        if not verify(candidate):
            retries += 1
            # Scripted correction isolates protocol mechanics, not model capability.
            candidate = case["expected"]
        if verify(candidate):
            first_commit = commit(candidate)
            committed = True
            if arm == "oracle_lost_ack_replay":
                replayed = True  # acknowledgement is lost after the first commit
                assert commit(candidate) == first_commit
    correct = committed and effects.get(case["operation_id"]) == case["expected"]
    return {
        "arm": arm, "operation_id": case["operation_id"],
        "schema_valid": schema_valid({"result": case["first_result"]}),
        "first_result_semantically_correct": case["first_result"] == case["expected"],
        "committed": committed, "correct_completion": correct,
        "false_commit": committed and not correct, "retries": retries,
        "lost_ack_replayed": replayed, "side_effect_count": effect_count,
        "duplicate_side_effects": max(0, effect_count - len(effects)),
        "oracle_available": oracle_available,
    }

def run(seed: int = DEFAULT_SEED, trials: int = DEFAULT_TRIALS):
    cases = scenarios(seed, trials)
    rows = [execute(arm, case) for arm in ARMS for case in cases]
    control = execute("oracle_typed_feedback",
        {"operation_id": "oracle-unavailable", "expected": "expected",
         "first_result": "wrong-but-schema-valid"}, oracle_available=False)
    control["arm"] = "oracle_unavailable_negative_control"
    return rows + [control]

def summarize(rows: Iterable[dict[str, Any]]):
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(row["arm"], []).append(row)
    result = []
    for arm, values in sorted(groups.items()):
        result.append({
            "record_type": "summary", "arm": arm, "trials": len(values),
            "schema_valid_responses": sum(x["schema_valid"] for x in values),
            "false_commits": sum(x["false_commit"] for x in values),
            "correct_completions": sum(x["correct_completion"] for x in values),
            "retries": sum(x["retries"] for x in values),
            "side_effect_count": sum(x["side_effect_count"] for x in values),
            "lost_ack_replays": sum(x["lost_ack_replayed"] for x in values),
            "duplicate_side_effects": sum(x["duplicate_side_effects"] for x in values),
        })
    return result

def main():
    rows = run()
    for row in rows:
        print(json.dumps({"record_type": "trial", **row}, sort_keys=True))
    for row in summarize(rows):
        print(json.dumps(row, sort_keys=True))

if __name__ == "__main__":
    main()
