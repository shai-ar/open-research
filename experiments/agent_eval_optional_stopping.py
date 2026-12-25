"""Exact null false-positive risk from repeatedly peeking at two Bernoulli arms.

The model assumes independent observations within and across arms, a common
null success probability, and equal sample sizes at each scheduled look.
"""
from __future__ import annotations

import argparse
import json
import math


def sequential_false_positive_probability(
    null_rate: float, looks: list[int], z_threshold: float = 1.96
) -> float:
    """Return P(any scheduled two-sided z-look crosses under equal-rate null).

    The dynamic program retains only paths that have not crossed at an earlier
    look. It uses the pooled-known-null standard error, not an estimated
    variance, so this is an exact calculation for the stated Bernoulli model.
    """
    if not math.isfinite(null_rate) or not 0.0 <= null_rate <= 1.0:
        raise ValueError("null_rate must be finite and in [0, 1]")
    if not looks or any(type(n) is not int or n <= 0 for n in looks):
        raise ValueError("looks must be a non-empty list of positive integers")
    if looks != sorted(set(looks)):
        raise ValueError("looks must be strictly increasing")
    if looks[-1] > 200:
        raise ValueError("maximum look is 200 for bounded exact computation")
    if not math.isfinite(z_threshold) or z_threshold <= 0:
        raise ValueError("z_threshold must be finite and positive")
    if null_rate in (0.0, 1.0):
        return 0.0

    q = 1.0 - null_rate
    # (successes in arm A, successes in arm B) -> probability of no prior hit.
    alive = {(0, 0): 1.0}
    crossed = 0.0
    look_set = set(looks)
    for n in range(1, looks[-1] + 1):
        next_alive: dict[tuple[int, int], float] = {}
        for (a, b), mass in alive.items():
            for da, pa in ((0, q), (1, null_rate)):
                for db, pb in ((0, q), (1, null_rate)):
                    state = (a + da, b + db)
                    weight = mass * pa * pb
                    if n in look_set:
                        # Divide after taking the square root: 2*p*q/n can underflow to zero
                        # for valid subnormal probabilities even when the standard
                        # error itself is representable.
                        standard_error = math.sqrt(2.0 * null_rate * q) / math.sqrt(n)
                        statistic = abs(state[0] - state[1]) / (n * standard_error)
                        if statistic >= z_threshold:
                            crossed += weight
                            continue
                    next_alive[state] = next_alive.get(state, 0.0) + weight
        alive = next_alive
    return min(1.0, max(0.0, crossed))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--null-rate", type=float, default=0.70)
    parser.add_argument("--looks", type=int, nargs="+", default=[10, 20, 40, 80])
    parser.add_argument("--z", type=float, default=1.96)
    args = parser.parse_args()
    result = {
        "model": "two independent equal-rate Bernoulli arms",
        "null_rate": args.null_rate,
        "looks": args.looks,
        "z_threshold": args.z,
        "sequential_false_positive_probability": sequential_false_positive_probability(
            args.null_rate, args.looks, args.z
        ),
        "limitation": "synthetic known-null model; not a benchmark or adaptive-policy evaluation",
    }
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
