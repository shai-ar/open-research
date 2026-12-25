"""Exact finite-sample ranking-risk calculator for repeated binary agent evaluations."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def _binomial_pmf(n: int, p: float) -> list[float]:
    if p == 0.0:
        return [1.0] + [0.0] * n
    if p == 1.0:
        return [0.0] * n + [1.0]
    log_p = math.log(p)
    log_q = math.log1p(-p)
    log_n_factorial = math.lgamma(n + 1)
    logs = [
        log_n_factorial - math.lgamma(k + 1) - math.lgamma(n - k + 1)
        + k * log_p + (n - k) * log_q
        for k in range(n + 1)
    ]
    peak = max(logs)
    weights = [math.exp(value - peak) for value in logs]
    total = math.fsum(weights)
    return [value / total for value in weights]


def pairwise_misranking_probability(p_better: float, p_worse: float, runs: int) -> float:
    """Return P(observed better score <= observed worse score), with independent runs."""
    for name, value in (("p_better", p_better), ("p_worse", p_worse)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} must be finite and in [0, 1]")
    if p_better <= p_worse:
        raise ValueError("p_better must be strictly greater than p_worse")
    if isinstance(runs, bool) or not isinstance(runs, int) or not 1 <= runs <= 10000:
        raise ValueError("runs must be an integer in [1, 10000]")

    better = _binomial_pmf(runs, float(p_better))
    worse = _binomial_pmf(runs, float(p_worse))
    tails = [0.0] * (runs + 1)
    running = 0.0
    for k in range(runs, -1, -1):
        running += worse[k]
        tails[k] = running
    return min(1.0, max(0.0, math.fsum(better[k] * tails[k] for k in range(runs + 1))))


def build_report(p_better: float, p_worse: float, run_counts: list[int]) -> dict:
    if not run_counts:
        raise ValueError("run_counts must not be empty")
    if any(isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 10000 for n in run_counts):
        raise ValueError("every run count must be an integer in [1, 10000]")
    return {
        "model": "independent_bernoulli_repeated_evaluations",
        "assumptions": {
            "independent_runs": True,
            "stationary_success_probabilities": True,
            "binary_outcome": True,
            "p_better": p_better,
            "p_worse": p_worse,
        },
        "results": [
            {"runs_per_configuration": n,
             "probability_observed_better_config_scores_no_higher": pairwise_misranking_probability(p_better, p_worse, n)}
            for n in run_counts
        ],
        "limitations": [
            "Synthetic Bernoulli model; not a reproduction of any agent benchmark.",
            "Assumes independent, identically distributed runs and fixed success probabilities.",
            "Does not model task heterogeneity, correlated seeds, costs, partial credit or adaptive stopping.",
            "A low pairwise misranking probability does not establish practical or statistical significance for a real benchmark."
        ]
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--better", type=float, default=0.72)
    parser.add_argument("--worse", type=float, default=0.68)
    parser.add_argument("--runs", type=int, nargs="+", default=[1, 3, 5, 10, 20])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rendered = json.dumps(build_report(args.better, args.worse, args.runs), indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
