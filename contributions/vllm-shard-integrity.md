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

## Independent strict checkpoint preflight (2026-12-19)

The hosted binary tests previously reproduced an omitted declared tensor even though the candidate filters duplicate and extraneous weights. `experiments/strict_safetensors_index.py` is an independent opt-in validation boundary, not a change to native vLLM: it checks unique JSON keys, valid relative shard paths, exact selected/declared shard coverage and the presence of every assigned tensor in the real safetensors header before iterator execution. It provides the candidate an explicit allowlist, preserves no-index fallback, and rejects broken or missing shard files. Seven standard-library contract tests passed locally; four additional genuine binary tests are integrated into pinned hosted CPU CI. Run `python3 experiments/test_strict_safetensors_index.py -v` and `python experiments/vllm_shard_runtime.py -v` (pinned runtime dependencies in workflow). The original candidate limitation remains reproduced, and the stricter preflight is only valid for a stable checkpoint snapshot. It does not guard concurrent replacement, native lazy/accelerated loader paths or inference, and no competing upstream patch is published.


## Installed release CPU checkpoint and inference gate (2026-12-20)

This independent acceptance lane uses the published v0.35.0 x86 CPU wheel pinned by release asset SHA256 `e4f71bdf01b433772c7b10f7bc4134e47ffba5f0ebe6a5eb6e9b39a3f5e0cc56`; the installed weight utility and model-loader source files are separately checked against release Git blob hashes. This is release compatibility, not the original upstream base/candidate revision.

The tiny locally generated Llama model is split into binary safetensors shards with real duplicate and unindexed values. The test verifies actual native lazy iterator duplicate behavior, rejects a missing assigned tensor before staging, and stages only index-declared tensors in a new disposable private directory. Native lazy/eager/threaded iterators must yield every correct tensor once and preserve exact values. Native vLLM then loads the staged checkpoint and performs an **unconstrained** greedy CPU generation, comparing token ID and log probability to the original tiny Torch model. Neither original files nor the installed loader are mutated. This independent stable-local-snapshot adapter is not a production checkpoint migration tool, does not cover accelerator-specific loaders or concurrent replacement, and does not establish upstream revision or deployment. Local portable preflight still passed all seven tests; the installed lane must complete before claiming its results.
