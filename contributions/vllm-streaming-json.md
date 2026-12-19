# vLLM #73621 — xLAM multi-token streaming arguments

[Issue #73621](https://github.com/vllm-project/vllm/issues/73621) overlaps active [PR #73628](https://github.com/vllm-project/vllm/pull/73628). This independent boundary experiment compares the upstream proposal (fork commit 7f10f81f1638787d0f270477c1572d8c3183c0ca) to the base (61fffbc9c81d802c8c0b61cc647f5291e6f59f5f); no competing fix is proposed.

The harness loads the actual unmodified xLAMToolParser class from each full SHA-verified source file, with deterministic IDs and lightweight protocol containers. Stream invocations receive explicit chunks instead of tokenizer/model output. For the selected ASCII patterns the standard-library regex API stands in for third-party regex. The accumulated tool arguments must parse as JSON and match expected values, with one name per tool.

| Scenario | Baseline | Existing candidate |
|---|---|---|
| Entire call delivered as one chunk | Name only, no arguments | Complete JSON |
| Two chunks | Name and opening brace only; invalid JSON | Complete JSON |
| Two compact calls in fenced JSON, decimal 1.50 | Comparison not asserted | Both calls complete and decoded values match |
| Wrapped call, empty arguments | Comparison not asserted | Empty object emitted |

Four local tests passed under CPython 3.12.16 on 2026-12-18. Reproduce online: `python3 experiments/vllm_xlam_streaming.py -v`; offline supply the two named verified files via `--source-dir`. [Raw test output](../experiments/results/vllm-xlam-streaming-2026-12-18.txt).

No actual vLLM protocol validation, GPU, tokenizer, SSE transport, or exhaustive grammar/regex test has been performed. Full upstream parser and integration suite, contributor coordination and maintainer review remain gates. No upstream writes.
