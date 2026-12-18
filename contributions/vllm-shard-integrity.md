# vLLM #73786 — duplicate tensor keys across indexed shards

[Issue #73786](https://github.com/vllm-project/vllm/issues/73786) overlaps open [PR #54230](https://github.com/vllm-project/vllm/pull/54230). This comparative boundary study tests that upstream proposal, not a competing implementation. The exact upstream base and fork commit are pinned and verified by Git blob SHA in the experiment; no upstream code is vendored.

The test executes the actual multithreaded iterator and candidate's index allowlist helper, including real thread-pool scheduling and index JSON parsing. The decoder and header lookup are controlled JSON fixtures with scalar markers, not Safetensors tensor deserialization. It compares multisets rather than assuming deterministic thread-completion order.

| Case | Base | Existing candidate |
|---|---|---|
| Duplicate name, differing marker + unindexed key | All four entries yielded | Only two index-authorized entries yielded |
| Ordinary index | Existing behavior | Same, no allowlist built |
| No index | Existing behavior | Same |
| Explicit allowlist with uncovered shard | Not applicable | ValueError |

Four tests passed on CPython 3.12.16 on 2026-12-18. Reproduce: `python3 experiments/vllm_shard_index.py -v`; offline, supply the two blob-verified sources named in the script via `--source-dir`. Raw transcript: [test results](../experiments/results/vllm-shard-index-2026-12-18.txt).

This confirms iterator-level routing only. Real safetensors, torch tensor equality, lazy/eager/accelerated backends, index completeness, and full model inference require upstream runtime testing. An unindexed shard may disable allowlist detection; the explicit allowlist error test is not a claim that every malformed checkpoint is rejected. Maintain coordination with the upstream contributor; no competing patch or upstream writes.
