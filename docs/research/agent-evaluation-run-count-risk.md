# Repeated-run ranking risk for binary agent evaluations

## Engineering question

How sensitive is a pairwise agent-configuration comparison to the number of independent benchmark runs when outcomes are binary? A single success rate is noisy; reporting a fixed run count without quantifying ranking uncertainty can overstate a small observed difference.

Wiedmann et al., *Agents Are Systems, Not Models: Rethinking Agentic Evaluation*, arXiv:2610.01618v2 (2026-12-01), report that repeated runs materially affect whether a configuration appears to complete and estimate that about five runs are needed for reliable comparisons in their specific testbed. This is a preprint result from their tasks and setup, not a universal sample-size rule: https://arxiv.org/abs/2610.01618

## Model and baseline

The baseline compares two configurations using independent Bernoulli outcomes with fixed success probabilities. The illustrative case uses p(A)=0.72 and p(B)=0.68. For n runs per configuration, the implementation computes exactly:

P(X_A <= X_B) = sum_k P(X_A=k) P(X_B>=k)

This includes ties, which matter for binary outcomes. It is the probability that the observed count for the truly better configuration is no higher than the observed count for the worse configuration. It is not a p-value, confidence interval, posterior probability, or benchmark estimate.

## Reproduction

Python 3.11+; standard library only.

```bash
python -m unittest tests.test_agent_eval_run_count -v
python -m experiments.agent_eval_run_count --better 0.72 --worse 0.68 --runs 1 3 5 10 20
python -m experiments.agent_eval_run_count --better 0.72 --worse 0.68 --runs 1 3 5 10 20 --output run-count-risk.json
python -m json.tool run-count-risk.json
```

The algorithm builds normalized binomial probability masses using a recurrence and sums the finite distribution; it uses no Monte Carlo sampling or external packages.

## Results

For the illustrative parameters, exact computed probabilities are:

| Independent runs per configuration | P(observed A <= B) |
|---:|---:|
| 1 | 0.769600 |
| 3 | 0.633330 |
| 5 | 0.581553 |
| 10 | 0.518738 |
| 20 | 0.458137 |

The high values partly reflect the tie-inclusive event: binary outcomes have coarse resolution, especially at small n. Even at 20 runs the model does not make a four-percentage-point difference reliably separable in this simple pairwise count comparison.

## Acceptance criteria

- Exact finite-distribution computation; no random seed or sampling variance.
- Reproducible, stable JSON output for identical arguments.
- Correct perfect-separation and single-run boundary cases.
- Reject non-finite/out-of-range probabilities and invalid run counts.
- Tests verify the risk falls for the documented fixed parameter pair as n increases.

## Limitations and enterprise relevance

The model assumes independent, identically distributed binary outcomes and stationary configuration success probabilities. It omits task heterogeneity, paired tasks, correlated seeds, partial credit, cost/latency, adaptive stopping, multiple comparisons, and evaluator drift. Real agent benchmarks should report per-task outcomes, repeated-run distributions, uncertainty and cost alongside aggregate success; this calculator only illustrates one source of ranking risk.

For enterprise model selection (for example, a financial-services document workflow or manufacturing exception triage), the tool can help plan a minimum repeated-run budget before comparing configurations. It cannot certify reliability, establish a meaningful effect size, or replace a task-stratified evaluation protocol.

No model, agent framework, external service, production data or upstream repository is executed or modified by this experiment.
