"""Deterministic counterexamples for lexical-density and coherence reward proxies.

This is a metric-contract audit, not a reproduction of MCPDisCo training or
its Sentence-BERT encoder. Embeddings are explicit fixtures so the limits of
cosine-only aggregation are inspectable and deterministic.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from typing import Sequence


def _tokens(text: str) -> list[str]:
    return re.findall(r"\\w+", text.casefold())


def keyword_density(text: str, keywords: Sequence[str]) -> float:
    """Fraction of text tokens covered by exact contiguous keyword n-grams.

    Keyword phrases are tokenized with the same rule as the text. Overlapping
    phrases contribute the union of covered token positions, so no token is
    counted more than once.
    """
    tokens = _tokens(text)
    if not tokens:
        return 0.0
    phrases = {
        tuple(_tokens(keyword))
        for keyword in keywords
        if _tokens(keyword)
    }
    covered: set[int] = set()
    for phrase in phrases:
        width = len(phrase)
        for start in range(len(tokens) - width + 1):
            if tuple(tokens[start:start + width]) == phrase:
                covered.update(range(start, start + width))
    return len(covered) / len(tokens)


def cosine(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right) or not left:
        raise ValueError("vectors must have the same non-zero dimension")
    if not all(math.isfinite(x) for x in (*left, *right)):
        raise ValueError("vectors must be finite")
    norm_left = math.sqrt(sum(x * x for x in left))
    norm_right = math.sqrt(sum(x * x for x in right))
    if norm_left == 0.0 or norm_right == 0.0:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (norm_left * norm_right)


def adjacent_coherence(vectors: Sequence[Sequence[float]]) -> float:
    if len(vectors) < 2:
        return 0.0
    similarities = [cosine(a, b) for a, b in zip(vectors, vectors[1:])]
    return sum((score + 1.0) / 2.0 for score in similarities) / len(similarities)


def combined_proxy(text: str, keywords: Sequence[str], vectors: Sequence[Sequence[float]],
                   coherence_weight: float = 0.5) -> dict[str, float]:
    if not math.isfinite(coherence_weight) or coherence_weight < 0:
        raise ValueError("coherence_weight must be finite and non-negative")
    density = keyword_density(text, keywords)
    coherence = adjacent_coherence(vectors)
    return {
        "keyword_density": density,
        "adjacent_coherence": coherence,
        "combined": density + coherence_weight * coherence,
    }


def audit_examples() -> dict[str, object]:
    keywords = ["payment", "approval"]
    stuffed = "payment approval payment approval payment approval"
    substantive = "The payment remains pending until an authorized reviewer approves it."
    # The same supplied vector is intentionally assigned to contradictory
    # sentences. This is a metric-collision fixture, not an encoder observation.
    contradictory = ["The payment is approved.", "The payment is not approved."]
    collision_vectors = [[1.0, 0.0], [1.0, 0.0]]
    return {
        "experiment": "mcp-reasoning-reward-proxy-counterexamples",
        "fixture_type": "synthetic_metric_contract_controls",
        "examples": {
            "keyword_stuffing": {
                "text": stuffed,
                "proxy": combined_proxy(stuffed, keywords, []),
                "interpretation": "High lexical density does not establish a correct plan.",
            },
            "substantive_answer": {
                "text": substantive,
                "proxy": combined_proxy(substantive, keywords, []),
                "interpretation": "A useful answer can have lower exact-keyword density.",
            },
            "negation_collision": {
                "sentences": contradictory,
                "fixture_vectors": collision_vectors,
                "adjacent_coherence": adjacent_coherence(collision_vectors),
                "interpretation": "Cosine aggregation cannot detect contradiction if the encoder representation collides.",
            },
        },
        "limitations": [
            "No Sentence-BERT model is loaded and no embedding collision is empirically claimed.",
            "No MCPDisCo code, weights, dataset, training run, or benchmark is reproduced.",
            "These fixtures establish non-identifiability of the proxies, not their measured error rate.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="optional JSON output path")
    args = parser.parse_args()
    rendered = json.dumps(audit_examples(), indent=2, sort_keys=True) + "\\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(rendered)
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
