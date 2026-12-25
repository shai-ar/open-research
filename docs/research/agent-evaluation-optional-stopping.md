# Repeated-look false-positive risk in binary agent evaluations

## Question

A fixed-run comparison and a repeated-run dependence model do not answer what happens when an evaluator inspects results after each batch and stops when a nominal significance threshold is crossed. Repeated peeking can increase false-positive risk even when both configurations have the same success probability.

## Model and baseline

The experiment uses two independent Bernoulli arms with the same known null success rate. At each prespecified equal sample size, it computes the two-sided difference in observed rates divided by the known-null standard error, and stops a path permanently if the absolute statistic reaches the configured threshold. A dynamic program propagates only paths that have not crossed at an earlier look.

The one-look result is the fixed-horizon baseline. The multiple-look result is the probability of crossing at least once under the same null. This isolates optional-stopping risk from the independent-run ranking calculation in PR #102 and the exchangeable within-arm correlation sensitivity in PR #104.

## Reproduction

Python 3.11+, standard library only:

```sh
python3 -m unittest tests.test_agent_eval_optional_stopping -v
python3 -m experiments.agent_eval_optional_stopping --null-rate 0.70 --looks 10 20 40 80 --z 1.96
```

The program emits deterministic JSON. The test suite checks a one-look result against direct finite binomial enumeration, monotonicity when additional looks are added, degenerate nulls, and invalid/bounded inputs.

## Acceptance criteria

- The dynamic program's one-look probability agrees with direct enumeration to 12 decimal places.
- Adding scheduled looks cannot reduce the probability of ever crossing.
- Invalid, duplicate, unsorted or unbounded schedules fail closed.
- The calculation uses no external dependencies or network data.

## Enterprise relevance

For financial-services model governance or logistics routing evaluations, repeated dashboard checks can turn a nominal fixed-horizon threshold into an uncalibrated stopping rule. This artifact quantifies one narrow null model; it does not prescribe a production sequential-testing policy. A governed evaluation should pre-register looks or use a validated sequential design.

## Limitations

The null rate is known and common to both arms; observations are independent, identically distributed and unpaired; both arms have equal sample sizes and share the same look schedule. The statistic uses a known-null standard error and a normal-style threshold, so this is an exact probability for the specified discrete rule, not a claim that the rule has nominal 5% size. It does not model task heterogeneity, paired tasks, correlated seeds, unknown nuisance parameters, adaptive allocation, non-binary outcomes, costs, or real agent benchmark data. It is not a reproduction of empirical results from any paper.

## Prior-art boundary

PR #102 computes tie-inclusive fixed-horizon ranking risk under independent Bernoulli outcomes. PR #104 extends that calculation with a beta-binomial within-arm dependence sensitivity model. This experiment addresses a different mechanism: repeated hypothesis looks under a common null. It reports false-positive crossing probability rather than pairwise ranking probability. It does not implement a general alpha-spending or confidence-sequence method.
