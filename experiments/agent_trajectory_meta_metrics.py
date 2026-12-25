"""Exact, auditable Tool Usage Entropy and Plan Distribution Divergence."""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from typing import Any


def _probability_distribution(value: Mapping[str, float], label: str) -> dict[str, float]:
    if not isinstance(value, Mapping) or not value:
        raise ValueError(f"{label} must be a non-empty mapping")
    result: dict[str, float] = {}
    for key, probability in value.items():
        if not isinstance(key, str) or not key:
            raise ValueError(f"{label} keys must be non-empty strings")
        if isinstance(probability, bool) or not isinstance(probability, (int, float)):
            raise ValueError(f"{label} probabilities must be numeric")
        probability = float(probability)
        if not math.isfinite(probability) or probability < 0:
            raise ValueError(f"{label} probabilities must be finite and non-negative")
        result[key] = probability
    total = math.fsum(result.values())
    if not math.isclose(total, 1.0, rel_tol=1e-9, abs_tol=1e-12):
        raise ValueError(f"{label} probabilities must sum to 1 (got {total!r})")
    return result


def tool_usage_entropy(tool_calls: Iterable[str]) -> float | None:
    """Return Shannon entropy in bits; None means no tool calls were observed."""
    calls = list(tool_calls)
    if not calls:
        return None
    if any(not isinstance(tool, str) or not tool for tool in calls):
        raise ValueError("tool calls must be non-empty tool-name strings")
    counts = Counter(calls)
    total = len(calls)
    return -math.fsum(
        (count / total) * math.log2(count / total)
        for count in counts.values()
    )


def kl_divergence_bits(current: Mapping[str, float], previous: Mapping[str, float]) -> float:
    """Compute D_KL(current || previous) in bits; return +inf on support loss."""
    p = _probability_distribution(current, "current plan")
    q = _probability_distribution(previous, "previous plan")
    terms = []
    for action, probability in p.items():
        if probability == 0:
            continue
        reference = q.get(action, 0.0)
        if reference == 0:
            return math.inf
        terms.append(probability * math.log2(probability / reference))
    return max(0.0, math.fsum(terms))


def plan_distribution_divergence(
    plans: Sequence[Mapping[str, float]],
) -> tuple[float | None, bool]:
    """Return mean adjacent directed KL in bits and whether it is infinite."""
    if not isinstance(plans, Sequence) or isinstance(plans, (str, bytes)):
        raise ValueError("plans must be a sequence of action distributions")
    normalized = [
        _probability_distribution(plan, f"plan {index}")
        for index, plan in enumerate(plans)
    ]
    if len(normalized) < 2:
        return None, False
    divergences = [
        kl_divergence_bits(normalized[index], normalized[index - 1])
        for index in range(1, len(normalized))
    ]
    if any(math.isinf(value) for value in divergences):
        return None, True
    return math.fsum(divergences) / len(divergences), False


def measure(
    tool_calls: Sequence[str], plans: Sequence[Mapping[str, float]]
) -> dict[str, Any]:
    divergence, divergence_infinite = plan_distribution_divergence(plans)
    return {
        "tool_usage_entropy_bits": tool_usage_entropy(tool_calls),
        "plan_distribution_divergence_bits": divergence,
        "plan_distribution_divergence_infinite": divergence_infinite,
        "tool_call_count": len(tool_calls),
        "plan_count": len(plans),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=("stable", "replanned"), default="replanned")
    args = parser.parse_args()
    tool_calls = ["search", "search", "fetch", "verify"] if args.scenario == "replanned" else ["search"] * 4
    plans = (
        [{"search": 0.75, "fetch": 0.25}, {"search": 0.25, "fetch": 0.75}]
        if args.scenario == "replanned"
        else [{"search": 1.0}, {"search": 1.0}]
    )
    print(json.dumps(measure(tool_calls, plans), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
