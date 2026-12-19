# Ray #68978 — split coordinator schema cache lifetime

[Issue #68978](https://github.com/ray-project/ray/issues/68978) has an active volunteer ([discussion](https://github.com/ray-project/ray/issues/68978#issuecomment-7585751779)). This independent diagnostic reproduces the cache boundary rather than creating a competing fix.

The harness executes actual `get_dataset_schema` and `_reset_state` methods from both pull and push split coordinators at the reporter's pinned revision 688f4e33254fe34001347b2923cee7edfff6ea5c. Source files are blob-verified. A controlled dataset supplies distinct schema markers and a fixture exposes active-executor state; these are not Arrow schemas or distributed actors.

- An early query caches a null marker; changing the underlying dataset to double leaves the shared coordinator cache stale.
- Actual epoch reset does not clear a cached int32 marker; the next epoch's int64 marker remains shadowed.
- An uncached lookup during execution fails before schema inference, while an existing cached lookup remains permitted.
- A manual post-completion invalidation in the fixture, under the schema lock, returns the updated marker. This is a causal intervention, not an implemented production fix or evidence about a safe completion hook.

Three tests, each exercising both coordinators, passed locally on CPython 3.12.16 on 2026-12-18; [raw transcript](../experiments/results/ray-split-schema-2026-12-18.txt). Run `python3 experiments/ray_split_schema.py -v`; offline supply the two named source files via `--source-dir`.

Remaining gates: coordinate with the volunteer, validate actual Arrow schema reconciliation across completed/aborted epochs and multi-consumer execution, preserve lock ordering and avoid inference during active execution. No upstream writes.


### Actual Arrow and Ray actor epochs (2026-12-19)
[Run 50523056678](https://github.com/shai-ar/open-research/actions/runs/50523056678) passed on exact Ray wheel 688f4e33254fe34001347b2923cee7edfff6ea5c, verified pull and push coordinator source blobs, Arrow 26.0.1, Python 3.11.18. Real local Ray actors consumed 40,000 rows across two consumers; an early schema query led both pull/push coordinators to retain null despite actual double Arrow data. Both implementations also consumed two 40,000-row epochs and returned stale int32 after actual int64 data; Arrow conversion failed with the stale schema and succeeded with the true schema. This is a real reproduced upstream defect, not an implemented safe lifecycle fix. Preserve active contributor coordination. Internal evidence only, not a competing upstream patch.
