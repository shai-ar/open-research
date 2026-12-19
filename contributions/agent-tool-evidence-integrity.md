# Evidence-gated tool actions under quiet failures

## Research motivation and references

- Obada Kraishan, [*Loud Failures, Quiet Failures: Fault Detection and Recovery in Tool-Using Language Model Agents*](https://arxiv.org/abs/2610.10062), arXiv preprint, October 7, 2026. Its abstract reports that agents detected explicit tool failures more often than plausible but wrong tool values. This motivates measuring semantic correctness separately from response schema validity. The published model study is not reproduced here.
- Yang Tian, Zhengpeng Shi and Bo Zhao, [*Beyond Function Calling: Benchmarking Tool-Using Agents under Tool-Environment Unreliability*](https://arxiv.org/abs/2606.25819), arXiv preprint, June 24, 2026. Its abstract describes evaluation across recoverable tool hazards, including execution and output drift, with deterministic tools and task outcomes. This local benchmark is a separate, smaller fault-injection design, not ToolBench-X or its dataset.
- Ola Hungerford, Sam Morrow and Luca Chang, [*Tool Annotations as Risk Vocabulary: What Hints Can and Can't Do*](https://blog.modelcontextprotocol.io/posts/2026-03-16-tool-annotations/), Model Context Protocol blog, March 16, 2026. Operational annotations are advisory rather than enforcement. A host should enforce write policy and recovery contracts, not infer safety from a hint alone.

References convey research context rather than proof of this implementation. The arXiv abstracts and bibliographic metadata were retrieved; the direct abstract pages were not independently accessible through the research interface on this run. No model results, benchmark datasets, or upstream code are copied.

## Enterprise problem and design

A tool-using workflow receives an inventory reading, then either creates a synthetic replenishment work order or decides no action is necessary. A well-typed but incorrect stock value can trigger the wrong work order or suppress a necessary one. Compare two deterministic host policies:

1. **Schema-only baseline:** check nonnegative integer stock and revision, attempt a bounded read recovery, derive quantity, use exact payload-bound idempotency and a server-side revision check, and reconcile a lost write acknowledgement by receipt lookup.
2. **Independent-evidence policy:** the same controls, plus require the primary and independently obtained reference reading to agree on quantity and revision before accepting either a write or a no-op. On disagreement, retry reads within a two-attempt bound, then abstain. Never blindly retry an ambiguous write.

Both policies use the same synthetic tool contracts, the same thirteen scenarios, and the same simulator oracle. The benchmark includes clean/no-action, explicit read error, invalid shape, transient low/high quiet corruption, persistent disagreement, stale revisions, a concurrent revision race, correlated corruption, and missing write acknowledgements/receipts. Correct completion is a correct business decision and matching simulated effect count; false acceptance is an accepted wrong decision. Wrong effects, abstentions, uncertain completions, and duplicate effects are reported separately.

## Actual local results

Run from the root using CPython 3.11+ (stdlib only):

```sh
python3 -m unittest discover -s tests -p test_agent_tool_integrity.py -v
python3 experiments/agent_tool_integrity.py
```

Ten contract tests passed locally, including a byte-content-equivalent check of the deterministic [raw results](../experiments/results/agent-tool-integrity-2026-12-19.json). The paired harness produced these counts (13 cases per policy):

| Metric | Schema only | Independent evidence |
| --- | ---: | ---: |
| Correct completions | 6 | 8 |
| False acceptances | 4 | 1 |
| Wrong effects | 3 | 1 |
| Abstentions | 2 | 3 |
| Uncertain outcomes | 1 | 1 |
| Duplicate effects | 0 | 0 |
| Primary read attempts | 15 | 20 |
| Reference read attempts | 0 | 18 |
| Write attempts | 11 | 9 |

The additional reads are an explicit integration cost, not a measured latency claim. A conflicting reference can prevent an otherwise correct action; correlated corruption still defeats agreement. The latter is a deliberate negative control, not hidden. A lost receipt leaves uncertainty even though the simulator knows the work order was applied. Both policies reject a stale revision at the simulated write service and reconcile a known receipt without duplicate effects.

## Reuse and limitations

Inventory fulfillment and logistics are the concrete domain here. Analogous non-clinical workflows include master-data changes, support ticket routing, and document approval queues: identify independently trustworthy evidence, bind a write to its approved payload and revision, preserve receipt identity, and escalate unknown outcomes. Integration teams must validate access control, authorization, authoritative-source freshness and independence, latency budgets, durable storage, transactional semantics and human-review boundaries in their own system.

This is a deterministic model-free synthetic comparison, not a benchmark of any commercial or open-weight LLM, MCP transport, production purchasing system, or enterprise KPI; no real service, regulated decision, external side effect, or credential is used. It demonstrates tradeoffs and failure classes, not guaranteed correctness or exactly-once behavior on real infrastructure.
