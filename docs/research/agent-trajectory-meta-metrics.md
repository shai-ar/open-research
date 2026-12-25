# Exact trajectory meta-metrics: tool entropy and plan divergence

## Question

Can two published trajectory statistics be computed deterministically from structured tool-call and plan-action records, with explicit behavior for empty traces and support changes?

## Primary source and prior art

Nath, Kumar, Yadav, Nambi and Chakraborty, [When Do Agents Go Wrong: A Failure-Centric Evaluation of Agentic Systems](https://arxiv.org/abs/2612.10794), arXiv:2612.10794v1, submitted 2026-12-07. Section 4 defines Tool Usage Entropy (TUE) as Shannon entropy over observed tool-call frequencies and Plan Distribution Divergence (PDD) as the mean directed KL divergence between adjacent plan action distributions. The paper's GAIA/WebVoyager measurements and human-evaluation results are author-reported preprint findings; this repository does not reproduce them.

The repository's [existing deterministic trajectory signals](mcp-agent-trajectory-signals.md) measure repeated calls at unchanged state versions, explicit plan-ID transitions, observation-to-action progress and actions per state change. This artifact implements the paper's distinct TUE/PDD formulae. It deliberately excludes Reasoning-Action Correlation (RAC): the repository has no independently validated reasoning-quality or plan-following labels, and inventing either would create an opaque evaluator.

## Definitions and implementation contract

For observed tool frequencies p(t), TUE = -sum p(t) log2 p(t), reported in bits. An empty trace is undefined (null), not zero. Repeated use of one tool has zero entropy; uniform use of four tools has two bits.

For consecutive plan action distributions P_k and P_(k-1), PDD is the arithmetic mean of D_KL(P_k || P_(k-1)), in bits. Direction is significant. Probabilities must be finite, non-negative and sum to one. If a positive-probability action in the current plan has zero probability in the previous plan, the KL term is infinite; the JSON report encodes this as plan_distribution_divergence_infinite=true with a null numeric value. Fewer than two plans yields an undefined PDD. No smoothing or pseudocount is silently introduced.

The implementation consumes already-structured tool names and action distributions. It does not infer plans from text, parse hidden reasoning, judge semantic correctness, or compare raw metric magnitudes across unrelated tool taxonomies.

## Reproduction

Python 3.11+, standard library only:

    python3 -m unittest tests.test_agent_trajectory_meta_metrics -v
    python3 -m experiments.agent_trajectory_meta_metrics --scenario stable
    python3 -m experiments.agent_trajectory_meta_metrics --scenario replanned

The tests cover entropy boundaries, undefined empty traces, invalid tool names, directed KL, zero-support infinity, adjacent-plan averaging, invalid probability distributions and standards-compliant finite JSON output.

## Acceptance and evidence boundary

Acceptance is deterministic arithmetic against the stated definitions, explicit undefined/infinite cases, and fail-closed validation of malformed distributions. The synthetic CLI examples are illustrations only; no agent, model, benchmark dataset, production trace, latency or enterprise deployment is measured.

## Enterprise applicability and limitations

For financial-services tool agents, TUE and PDD can describe whether an execution concentrates on a narrow tool set or changes action allocation sharply after replanning. For logistics, the same statistics can summarize route-planning tool selection across revisions. Neither metric says whether a tool choice is appropriate: low entropy can be efficient specialization or pathological fixation, and high PDD can be justified adaptation or instability. Interpret them alongside task outcomes, tool success, state changes, domain constraints and independently checked effects.

TUE depends on tool naming and taxonomy; aliases and versioned names can inflate apparent diversity. PDD depends on comparable action categories across plans, and directed KL is infinite under support loss. Smoothing changes the metric and is intentionally left to a separately documented policy. The paper's own empirical results are not reproduced here.
