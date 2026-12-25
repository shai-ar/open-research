# Correlated repeated-run risk in binary agent evaluation

## Problem and relationship to the independent baseline

A repeated-run comparison can overstate how quickly ranking uncertainty falls when outcomes share task-population or environment effects. The companion [independent Bernoulli calculator](https://github.com/shai-ar/open-research/pull/102) fixes each configuration's success probability and assumes every run is independent. This experiment isolates one alternative: a configuration-specific latent success probability that is drawn once, then reused across its repeated binary runs.

This is a sensitivity model, not an estimate of real benchmark correlation. It is useful when an evaluation repeatedly samples a similar task mix, deployment context, or benchmark slice and the evaluator wants to understand how an assumed within-configuration intraclass correlation changes ranking risk.

## Model

For each configuration (c\), draw (P_c \sim \operatorname{Beta}(\alpha_c,\beta_c)\). Conditional on (P_c\), each of its (n\) binary outcomes is Bernoulli((P_c\)). Parameterize the beta distribution by the marginal mean (p_c\) and within-configuration intraclass correlation \(\rho_c\):

\[
\kappa_c = \frac{1-\rho_c}{\rho_c},\qquad
\alpha_c=p_c\kappa_c,\qquad
\beta_c=(1-p_c)\kappa_c.
\]

The induced count is beta-binomial. At \(\rho=0\), the limiting distribution is binomial. At \(\rho=1\), all runs for a configuration are identical. The two configurations' latent probabilities are independent; their correlations may differ.

The reported event includes ties:

\[
\Pr(X_{\mathrm{better}} \le X_{\mathrm{worse}}).
\]

The implementation evaluates the beta-binomial probability mass by a log-probability recurrence, then sums the better configuration's mass against the worse configuration's reverse cumulative tail. This avoids direct factorials and avoids subtracting large log-gamma values when \(\rho\) is close to zero.

## Reproduction

Python 3.11+; standard library only.

\`\`\`sh
python3 -m unittest tests.test_agent_eval_correlated_run_risk -v
python3 -m experiments.agent_eval_correlated_run_risk \
  --better 0.72 --worse 0.68 --runs 1 5 10 20 100 \
  --rho-better 0.5 --rho-worse 0.5
\`\`\`

Acceptance criteria:

- The probability mass sums to one and contains no negative values.
- Zero correlation matches the independent-binomial baseline.
- One run is invariant to the correlation parameter.
- Perfect correlation matches the closed-form endpoint.
- Invalid probabilities, correlations and run counts are rejected.
- A 10,000-run small-correlation case remains finite and normalized.

## Deterministic results

For illustrative marginal success probabilities (p_{better}=0.72) and (p_{worse}=0.68), with the same assumed \(\rho=0.5\) for both configurations:

| Runs per configuration | Independent baseline | Beta-binomial sensitivity |
| ---: | ---: | ---: |
| 1 | 0.769600 | 0.769600 |
| 5 | 0.581553 | 0.606195 |
| 20 | 0.458137 | 0.526369 |
| 100 | 0.294189 | 0.484925 |

These values are exact calculations under the stated model, not measured benchmark outcomes. With one run, within-configuration correlation has no effect. As run count grows, the independent model's ranking risk falls much faster than the correlated sensitivity case. This illustrates why more repeated runs do not necessarily provide the same information as more independent task coverage.

## Enterprise applicability and tradeoffs

For model acceptance in financial services, manufacturing inspection, retail ranking, or public-service triage, a repeated fixed benchmark may share latent task-mix or environment effects. This model provides a transparent sensitivity bound before interpreting repeated-run rankings. It does not replace stratified sampling, paired-task analysis, confidence intervals from observed data, or a preregistered evaluation design.

## Limitations and prior-art boundary

- The latent probability is stationary within each configuration and one evaluation batch.
- Latent probabilities are independent across configurations; shared tasks can induce cross-configuration dependence not represented here.
- The model does not represent paired task outcomes, task strata, non-binary/partial-credit scores, adaptive stopping, cost, latency, or model-specific failure modes.
- The correlation parameter is supplied by the analyst, not inferred from traces.
- No LLM, agent, GAIA, WebVoyager, production trace, or external benchmark is run.

This is a mathematical extension of the independent-run calculation in PR #102, not a reproduction of the empirical findings in Wiedmann et al., *Agents Are Systems, Not Models: Rethinking Agentic Evaluation*, arXiv:2610.01618v2 (2026-12-01).
