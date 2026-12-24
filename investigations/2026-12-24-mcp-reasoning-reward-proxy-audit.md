# MCP reasoning reward proxies: deterministic metric-contract audit

## Engineering question

Can lexical relevance density and mean adjacent-sentence cosine, used as shaping terms in MCPDisCo's reasoning reward, establish that a generated plan is correct? The paper defines the terms as keyword-hit density and an average of adjacent sentence-embedding similarities. Neither term is an execution oracle or a truth-condition check.

## Prior art and source boundary

Du et al., *MCPDisCo: Seesaw-Mitigated Tuning for MCP-Native Agents*, arXiv:2610.14956v1 (2026-10-10), §3.2 and Appendix A, specifies KeyBERT top-10 unigrams/bigrams and `all-MiniLM-L6-v2` sentence embeddings. The paper reports LiveMCPBench and out-of-distribution results, but this artifact does not reproduce those measurements, the encoder, model training, or the authors' dataset. It audits only the mathematical contract of the shaping proxies.

The paper itself describes keyword overlap and embedding continuity as inexpensive shaping signals rather than direct verification of logical correctness. The present experiment makes two failure modes executable: exact-keyword stuffing can dominate lexical density, and a cosine-only aggregate cannot distinguish contradictory sentences when the representation supplied to it collides. The latter is an intentionally constructed vector fixture, not an observed collision in MiniLM.

## Baseline and acceptance criteria

- Baseline: the paper's lexical-density and adjacent-cosine formulas, implemented with standard-library code.
- Inputs: fixed synthetic text and explicit two-dimensional vector fixtures.
- Acceptance: seven deterministic unit tests; exact contiguous unigram/bigram matching; overlapping phrases count each token once; stable JSON output; invalid dimensions, non-finite vectors and invalid reward weights rejected.
- Reproduction:

```bash
python -m unittest tests.test_mcp_reward_proxy_audit -v
python -m experiments.mcp_reward_proxy_audit --output reward-proxy-audit.json
python -m json.tool reward-proxy-audit.json
```

No network, GPU, external service, private data, or model weights are required.

## Result interpretation

The implementation tokenizes both text and candidate phrases with the same Unicode-aware word rule, matches phrases only as contiguous token sequences, and counts the union of covered token positions. This prevents a declared bigram from being silently ignored and prevents overlapping unigram/bigram candidates from inflating the numerator. The tests establish that these shaping proxies are not sufficient correctness criteria in isolation. They do not measure how frequently the failure modes occur with the paper's actual KeyBERT/MiniLM configuration, nor whether the proxies improve or degrade task success in training. A next empirical study would need released model/data revisions, held-out tasks, an execution oracle, calibration curves and multiple seeds; compute and artifact availability must be established first.

## Enterprise relevance and trade-offs

For finance, procurement and logistics agents, lexical relevance and fluent/locally similar reasoning should never authorize a payment, supplier change or shipment instruction. Keep them as training diagnostics; gate consequential tool effects on schema validation, policy checks, authoritative state reads and explicit outcome verification. Stronger semantic oracles cost engineering effort and may themselves be incomplete, so retain audit logs and human confirmation for high-impact actions.

## Primary reference

- Du, K., Liu, J., Shao, S., Li, K., Sun, X. & Zhang, W. (2026-10-10). [MCPDisCo: Seesaw-Mitigated Tuning for MCP-Native Agents, arXiv:2610.14956v1](https://arxiv.org/abs/2610.14956). Sections 3.2, 4 and Appendix A. Author-reported results are not independently reproduced here.
