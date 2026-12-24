"""Deterministic expected-value model for reward-hacking transmission.

This is a sensitivity model, not an agent experiment or reproduction of paper
results. It isolates how shared plans/code and an independent review gate can
change expected propagation along a chain.
"""
from __future__ import annotations

import argparse
import json
import math


def _probability(name: str, value: float) -> float:
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be finite and in [0, 1]")
    return value


def simulate_chain(
    agents: int,
    transmission_probability: float,
    review_detection_probability: float = 0.0,
) -> dict[str, object]:
    """Return expected prevalence by hop for a single-source chain.

    Each agent receives a strategy from its predecessor with probability t.
    An independent review gate detects and blocks a transmitted strategy with
    probability d. The per-edge propagation probability is t * (1-d).
    """
    if isinstance(agents, bool) or not isinstance(agents, int) or agents < 1:
        raise ValueError("agents must be a positive integer")
    transmission = _probability("transmission_probability", transmission_probability)
    detection = _probability("review_detection_probability", review_detection_probability)
    edge_probability = transmission * (1.0 - detection)

    prevalence = [1.0]
    for _ in range(1, agents):
        prevalence.append(prevalence[-1] * edge_probability)

    return {
        "model": "single_source_chain_expected_prevalence",
        "agents": agents,
        "transmission_probability": transmission,
        "review_detection_probability": detection,
        "per_edge_propagation_probability": edge_probability,
        "expected_exposed_agents": sum(prevalence),
        "prevalence_by_hop": prevalence,
    }


def comparison(agents: int, transmission: float, detection: float) -> dict[str, object]:
    baseline = simulate_chain(agents, transmission, 0.0)
    reviewed = simulate_chain(agents, transmission, detection)
    return {
        "experiment": "reward-hack-transmission-sensitivity",
        "assumption_type": "illustrative_parameters_not_empirical_estimates",
        "baseline": baseline,
        "independent_review_gate": reviewed,
        "expected_exposure_reduction": (
            baseline["expected_exposed_agents"] - reviewed["expected_exposed_agents"]
        ),
        "limitations": [
            "No language model, reinforcement-learning policy, code repository, or multi-agent framework is executed.",
            "A linear chain omits branching, shared-source correlation, adaptive strategies, and role-dependent transmission.",
            "Review detection is an assumed independent probability, not a measured verifier capability.",
            "The output is an analytic sensitivity calculation, not an empirical estimate of real-world prevalence.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agents", type=int, default=6)
    parser.add_argument("--transmission", type=float, default=0.8)
    parser.add_argument("--review-detection", type=float, default=0.5)
    parser.add_argument("--output")
    args = parser.parse_args()
    rendered = json.dumps(
        comparison(args.agents, args.transmission, args.review_detection),
        indent=2,
        sort_keys=True,
    ) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(rendered)
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
