# Ray #68978 — split coordinator schema cache lifetime

[Issue #68978](https://github.com/ray-project/ray/issues/68978) has an active volunteer ([discussion](https://github.com/ray-project/ray/issues/68978#issuecomment-7585751779)). This independent diagnostic reproduces the cache boundary rather than creating a competing fix.

The harness executes actual `get_dataset_schema` and `_reset_state` methods from both pull and push split coordinators at the reporter's pinned revision 688f4e33254fe34001347b2923cee7edfff6ea5c. Source files are blob-verified. A controlled dataset supplies distinct schema markers and a fixture exposes active-executor state; these are not Arrow schemas or distributed actors.

- An early query caches a null marker; changing the underlying dataset to double leaves the shared coordinator cache stale.
- Actual epoch reset does not clear a cached int32 marker; the next epoch's int64 marker remains shadowed.
- An uncached lookup during execution fails before schema inference, while an existing cached lookup remains permitted.
- A manual post-completion invalidation in the fixture, under the schema lock, returns the updated marker. This is a causal intervention, not an implemented production fix or evidence about a safe completion hook.

Three tests, each exercising both coordinators, passed locally on CPython 3.12.16 on 2026-12-18; [raw transcript](../experiments/results/ray-split-schema-2026-12-18.txt). Run `python3 experiments/ray_split_schema.py -v`; offline supply the two named source files via `--source-dir`.

Remaining gates: coordinate with the volunteer, validate actual Arrow schema reconciliation across completed/aborted epochs and multi-consumer execution, preserve lock ordering and avoid inference during active execution. No upstream writes.
