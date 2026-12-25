"""Exact ranking-risk analysis with exchangeable within-configuration correlation.

Each configuration has a latent success probability drawn once from a Beta
distribution. Conditional on that probability, its repeated binary outcomes are
independent. Marginally, outcomes within one configuration are beta-binomial
and have intraclass correlation rho.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def _validate_probability(name: str, value: float) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not 0.0 <= value <= 1.0):
        raise ValueError(f"{name} must be finite and in [0, 1]")
    return float(value)


def _validate_runs(runs: int) -> int:
    if isinstance(runs, bool) or not isinstance(runs, int) or not 1 <= runs <= 10000:
        raise ValueError("runs must be an integer in [1, 10000]")
    return runs


def _binomial_pmf(n: int, p: float) -> list[float]:
    if p == 0.0:
        return [1.0] + [0.0] * n
    if p == 1.0:
        return [0.0] * n + [1.0]
    logs = [
        math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
        + k * math.log(p) + (n - k) * math.log1p(-p)
        for k in range(n + 1)
    ]
    peak = max(logs)
    weights = [math.exp(value - peak) for value in logs]
    total = math.fsum(weights)
    return [value / total for value in weights]


def beta_binomial_pmf(n: int, mean: float, rho: float) -> list[float]:
    """Return P(X=k), k=0..n, for a beta-binomial with mean and ICC rho.

    rho=0 is the binomial limit; rho=1 is the perfectly correlated limit in
    which all n outcomes are identical. The recurrence avoids subtracting
    large log-gamma values when rho is close to zero.
    """
    n = _validate_runs(n)
    mean = _validate_probability("mean", mean)
    rho = _validate_probability("rho", rho)
    if mean == 0.0:
        return [1.0] + [0.0] * n
    if mean == 1.0:
        return [0.0] * n + [1.0]
    if rho == 0.0:
        return _binomial_pmf(n, mean)
    if rho == 1.0:
        return [1.0 - mean] + [0.0] * (n - 1) + [mean]

    concentration = (1.0 - rho) / rho
    alpha = mean * concentration
    beta = (1.0 - mean) * concentration

    # P(X=0) = product((beta+i)/(alpha+beta+i)).
    log_probability = math.fsum(
        math.log(beta + i) - math.log(concentration + i)
        for i in range(n)
    )
    logs = [log_probability]
    for k in range(n):
        log_probability += (
            math.log(n - k) - math.log(k + 1)
            + math.log(alpha + k) - math.log(beta + n - k - 1)
        )
        logs.append(log_probability)

    peak = max(logs)
    weights = [math.exp(value - peak) for value in logs]
    total = math.fsum(weights)
    return [value / total for value in weights]


def pairwise_misranking_probability(
    p_better: float,
    p_worse: float,
    runs: int,
    rho_better: float = 0.0,
    rho_worse: float = 0.0,
) -> float:
    """Return P(score_better <= score_worse), including ties.

    The two configurations have independent latent probabilities. Each
    configuration may have a different exchangeable within-run ICC.
    """
    p_better = _validate_probability("p_better", p_better)
    p_worse = _validate_probability("p_worse", p_worse)
    rho_better = _validate_probability("rho_better", rho_better)
    rho_worse = _validate_probability("rho_worse", rho_worse)
    runs = _validate_runs(runs)
    if p_better <= p_worse:
        raise ValueError("p_better must be strictly greater than p_worse")

    better = beta_binomial_pmf(runs, p_better, rho_better)
    worse = beta_binomial_pmf(runs, p_worse, rho_worse)
    worse_tails = [0.0] * (runs + 1)
    running = 0.0
    for k in range(runs, -1, -1):
        running += worse[k]
        worse_tails[k] = running
    return min(1.0, max(0.0, math.fsum(
        better[k] * worse_tails[k] for k in range(runs + 1)
    )))


def build_report(
    p_better: float,
    p_worse: float,
    run_counts: list[int],
    rho_better: float,
    rho_worse: float,
) -> dict:
    if not run_counts:
        raise ValueError("run_counts must not be empty")
    for count in run_counts:
        _validate_runs(count)
    p_better = _validate_probability("p_better", p_better)
    p_worse = _validate_probability("p_worse", p_worse)
    rho_better = _validate_probability("rho_better", rho_better)
    rho_worse = _validate_probability("rho_worse", rho_worse)
    if p_better <= p_worse:
        raise ValueError("p_better must be strictly greater than p_worse")
    return {
        "model": "independent_beta_binomial_mixtures",
        "assumptions": {
            "binary_outcomes": True,
            "latent_success_probability_drawn_once_per_configuration": True,
            "within_configuration_exchangeable_correlation": True,
            "independent_latent_probabilities_across_configurations": True,
            "p_better": p_better,
            "p_worse": p_worse,
            "rho_better": rho_better,
            "rho_worse": rho_worse,
        },
        "results": [
            {
                "runs_per_configuration": count,
                "independent_baseline_risk": pairwise_misranking_probability(
                    p_better, p_worse, count, 0.0, 0.0
                ),
                "correlated_run_risk": pairwise_misranking_probability(
                    p_better, p_worse, count, rho_better, rho_worse
                ),
            }
            for count in run_counts
        ],
        "limitations": [
            "Analytic sensitivity model; not an LLM or agent benchmark reproduction.",
            "Assumes one stationary latent success probability per configuration.",
            "Assumes independent latent probabilities across configurations.",
            "Does not model paired tasks, cross-configuration correlation, task strata, non-binary scores, costs, or adaptive stopping.",
            "The intraclass correlation is an input sensitivity parameter, not estimated from observed benchmark data.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--better", type=float, default=0.72)
    parser.add_argument("--worse", type=float, default=0.68)
    parser.add_argument("--runs", type=int, nargs="+", default=[1, 5, 10, 20, 100])
    parser.add_argument("--rho-better", type=float, default=0.5)
    parser.add_argument("--rho-worse", type=float, default=0.5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rendered = json.dumps(build_report(
        args.better, args.worse, args.runs, args.rho_better, args.rho_worse
    ), indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
