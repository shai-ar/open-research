# Effect and receipt scoring under ambiguous tool outcomes

## Question

When a tool acknowledgement is lost or retried, which evaluation signal distinguishes a successful intended mutation from a plausible answer, a matching but unrelated state, or a duplicate effect?

This is a deterministic synthetic experiment motivated by trace-grounded effect evaluation in DynamicMCPBench. It compares four scoring policies over the same frozen outcomes; it does not evaluate an LLM or implement an MCP transport.

## Baselines

1. **Answer-only:** accepts the fixed completion string `done`.
2. **Exact tool trace:** requires exactly one canonical `reserve` call with the expected operation ID and payload digest.
3. **Effect checkpoint:** requires the observed reservation multiset to equal the intended business-state effect, independent of call path.
4. **Effect plus receipt:** additionally requires exactly one `applied` receipt for the operation ID and canonical payload SHA-256.

Ground truth is operation-specific: the requested operation must have caused exactly one intended reservation. An equivalent state created by another operation is not sufficient evidence of this operation's completion.

## Reproduction

Python 3.11+; standard library only; no network or third-party packages.

```sh
python3 -m unittest discover -s tests -p 'test_effect_receipt_scoring.py' -v
python3 -m experiments.effect_receipt_scoring
```

The JSON output is preserved at `experiments/results/effect-receipt-scoring.json`. The fixture has seven deterministic scenarios: normal completion, applied/lost acknowledgement, unapplied/lost acknowledgement, idempotent duplicate retry, equivalent external state, conflicting operation-ID reuse, and non-idempotent duplicate effect.

## Local result

Executed locally with CPython 3.13. All seven tests passed. The deterministic fixture produced:

| Scorer | False successes | False failures | True positives | True negatives |
| --- | ---: | ---: | ---: | ---: |
| Answer-only | 4 | 1 | 2 | 0 |
| Exact tool trace | 2 | 1 | 2 | 2 |
| Effect checkpoint | 1 | 0 | 3 | 3 |
| Effect plus receipt | 0 | 0 | 3 | 4 |

Within this deliberately small fixture, answer-only scoring accepts four unsuccessful outcomes. Exact-path scoring rejects an idempotent retry despite the correct final effect. A path-agnostic state checkpoint accepts an equivalent state produced without evidence that the requested operation ran. Requiring a matching receipt removes that false success in this fixture while retaining the applied-but-unacknowledged case.

These are fixture counts, not estimated production error rates. No confidence interval or generalization to real agents is warranted.

## Acceptance criteria and controls

- All seven scenarios have explicit expected operation-level truth, state, call trace and receipt evidence.
- Four scorers are evaluated on identical scenarios and confusion counts are computed from the same truth labels.
- Same-ID/same-payload retry is distinguished from same-ID/conflicting-payload reuse.
- The equivalent-state case tests causal attribution rather than merely matching final state.
- Tests assert deterministic output, exact scorer behavior and fail-closed duplicate/conflict handling.
- The implementation is standard-library-only and performs no external I/O.

## Enterprise relevance

For payment initiation, inventory reservation, logistics dispatch or case-management mutation, a plausible assistant response or matching state snapshot may not establish that the specific requested operation committed. Operation-scoped receipts can help reconcile ambiguous acknowledgements, but only if their durability, identity binding and trust model are independently established.

## Limitations

The fixture's receipts are trusted in-memory values, not signed credentials or durable database records. It does not test concurrent writers, transaction isolation, process crashes, receipt expiry, storage replication, actual MCP SDK wire conformance, authorization, a live model, latency, or exactly-once effects. A production design must define receipt issuer, retention, payload canonicalization, operation identity, tenant scope, and conflict semantics. The zero false-success result is limited to these seven constructed cases.

## Prior-art boundary

DynamicMCPBench already studies trace-grounded, path-agnostic effect checkpoints. This experiment does not claim that idea as novel. Its narrow comparison is whether operation-bound receipt evidence changes evaluator outcomes when the observed state can be equivalent but causally unrelated, or when acknowledgement and retry behavior obscure the result. Existing repository work on semantic oracles and evidence-bounded reporting remains complementary rather than reproduced here.
