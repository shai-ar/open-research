"""Deterministic tool-boundary fault persistence and retry experiment.

This is a small protocol-mechanism model, not an MCP client or production benchmark.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    name: str
    outcomes: tuple[str, ...]


SCENARIOS = (
    Scenario("transient", ("unavailable", "success")),
    Scenario("permanent", ("unavailable",) * 5),
    Scenario("intermittent", ("unavailable", "unavailable", "success",
                              "unavailable", "success")),
    Scenario("lost_ack", ("lost_ack", "success")),
)


@dataclass(frozen=True)
class Result:
    scenario: str
    max_attempts: int
    idempotency: bool
    completed: int
    attempts: int
    duplicate_effects: int
    exhausted: int


def run_scenario(scenario: Scenario, *, operations: int = 20,
                 max_attempts: int = 3, idempotency: bool = True) -> Result:
    """Run identical operation IDs against a deterministic fault sequence.

    Each operation starts at the beginning of the scenario schedule. `lost_ack`
    commits an effect but hides its response. A retry can therefore duplicate
    the effect unless the service deduplicates by operation ID.
    """
    if operations < 1:
        raise ValueError("operations must be positive")
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")
    effects: dict[str, int] = {}
    attempts = completed = exhausted = 0

    for index in range(operations):
        operation_id = f"op-{index}"
        succeeded = False
        for attempt in range(max_attempts):
            attempts += 1
            outcome = scenario.outcomes[min(attempt, len(scenario.outcomes) - 1)]
            if outcome == "unavailable":
                continue
            if outcome in ("success", "lost_ack"):
                if idempotency:
                    effects.setdefault(operation_id, 1)
                else:
                    effects[operation_id] = effects.get(operation_id, 0) + 1
                if outcome == "lost_ack":
                    continue
                succeeded = True
                completed += 1
                break
            raise ValueError(f"unknown outcome: {outcome}")
        if not succeeded:
            exhausted += 1

    duplicates = sum(max(0, count - 1) for count in effects.values())
    return Result(scenario.name, max_attempts, idempotency, completed,
                  attempts, duplicates, exhausted)


def matrix(operations: int = 20) -> list[Result]:
    """Compare fail-fast and bounded retry with/without operation deduplication."""
    rows = []
    for scenario in SCENARIOS:
        for attempts in (1, 3):
            for idempotency in (False, True):
                rows.append(run_scenario(
                    scenario, operations=operations, max_attempts=attempts,
                    idempotency=idempotency))
    return rows


def main() -> None:
    for row in matrix():
        print(
            f"{row.scenario:12} max_attempts={row.max_attempts} "
            f"idempotency={str(row.idempotency):5} "
            f"completed={row.completed:2} attempts={row.attempts:3} "
            f"duplicates={row.duplicate_effects:2} exhausted={row.exhausted:2}"
        )


if __name__ == "__main__":
    main()
