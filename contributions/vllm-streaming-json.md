# vLLM #73621 — xLAM multi-token streaming arguments

[Issue #73621](https://github.com/vllm-project/vllm/issues/73621) overlapped [PR #73628](https://github.com/vllm-project/vllm/pull/73628). This independent boundary experiment compares the upstream proposal (fork commit 7f10f81f1638787d0f270477c1572d8c3183c0ca) to the base (61fffbc9c81d802c8c0b61cc647f5291e6f59f5f); no competing fix is proposed.

The harness loads the actual unmodified xLAMToolParser class from each full SHA-verified source file, with deterministic IDs and lightweight protocol containers. Stream invocations receive explicit chunks instead of tokenizer/model output. For the selected ASCII patterns the standard-library regex API stands in for third-party regex. The accumulated tool arguments must parse as JSON and match expected values, with one name per tool.

| Scenario | Baseline | Existing candidate |
|---|---|---|
| Entire call delivered as one chunk | Name only, no arguments | Complete JSON |
| Two chunks | Name and opening brace only; invalid JSON | Complete JSON |
| Two compact calls in fenced JSON, decimal 1.50 | Comparison not asserted | Both calls complete and decoded values match |
| Wrapped call, empty arguments | Comparison not asserted | Empty object emitted |

Four local tests passed under CPython 3.12.16 on 2026-12-18. Reproduce online: `python3 experiments/vllm_xlam_streaming.py -v`; offline supply the two named verified files via `--source-dir`. [Raw test output](../experiments/results/vllm-xlam-streaming-2026-12-18.txt).

No actual vLLM protocol validation, GPU, tokenizer, SSE transport, or exhaustive grammar/regex test has been performed. Full upstream parser and integration suite, contributor coordination and maintainer review remain gates. No upstream writes.

## Current upstream and independent completed-output fallback (2026-12-19)

PR #73628 closed unmerged at 05:40:20 UTC. The actual parser at upstream main `f943c94721223f4f11613370a8c01f832943f471` has the same Git blob `d2184dc6be87c5d75cfc3996cb7659d0b3a1d850` as the original base. The runtime now pins and tests that main revision, rather than confusing the closed proposal with upstream's current code. The existing expected failure for two complete calls in one delta remains explicit.

`experiments/xlam_complete_array.py` is an opt-in completed-output fallback, not an upstream or native incremental parser fix. It buffers bounded text, releases no tool calls until a complete supported JSON array validates, rejects malformed or duplicate-key JSON, nonfinite arguments, unexpected call structure, excessive size/count and repeated finalization. Supports bare arrays and exact tool_call/JSON fence wrappers. It keeps all declared calls including nested/empty arguments and uses real protocol objects and serialization in the new runtime case. Four portable test groups cover all two-way and uniform chunk splits of nested, Unicode and brace-containing examples, wrappers, malformed inputs and limits. It intentionally trades first-call latency for correctness; callers must separately validate tool authorization/schema and model framing. It does not repair native incremental streaming, actual model tokenization or serving/SSE deployment. No upstream writes.

## Indexed empty-argument correction (2026-12-20)

The current observed upstream main `7393c3df79c60baf381675bb1f75557dd7142ca2` still has parser blob `d2184dc6be87c5d75cfc3996cb7659d0b3a1d850`. [#73621](https://github.com/vllm-project/vllm/issues/73621) remains open; the pinned candidate #73628 was closed unmerged. [#74998](https://github.com/vllm-project/vllm/pull/74998) is a separate open non-streaming proposal. No upstream submission is made.

The original candidate searches for an empty argument object anywhere in the accumulated response and attributes it to the current tool. Two independent negative controls reproduce the error using the actual pinned parser: an empty second call overwrites the first nonempty call and prevents the second name from being emitted; an empty first call causes a later nonempty call to emit an empty object. Both yield incorrect reconstructed arguments.

The minimal experimental overlay removes that global shortcut from the verified candidate AST, leaving its existing indexed argument handling and state transitions intact. The original source and negative controls are preserved. The portable harness asserts exact name and decoded argument mapping for four mixed/empty cases, including all 562 two-part splits and fixed chunk-width schedules combined. Both original boundary and fallback suites pass locally, with 8 portable parser groups and 4 completed-array groups. [Actual local output](../experiments/results/vllm-xlam-empty-args-2026-12-20.txt). Hosted runtime tests separately exercise actual synthetic tokenizer IDs and upstream DTO serialization with widths 1, 2, 7 and whole output; their result must be verified against hosted logs before claiming runtime success.

Reproduce with the existing commands and immutable source pins above. This is a scoped, executable overlay of the native parser method for comparative research, not a patch applied to deployed vLLM. It addresses compact mixed empty/nonempty argument calls; nested names/objects, ambiguous regex matches, arbitrary Unicode token decoding, malformed input, final serving reconciliation, actual model tokenizer and HTTP SSE remain unverified. For enterprise work-order or transactional agents, routing arguments to the wrong tool can produce incorrect effects even when each individual JSON object is valid; validate the reconstructed call mapping before execution. Retain the completed-array fallback as a separate conservative tradeoff. Keep this PR draft pending full native and maintainer gates.

To avoid amplifying raw-source traffic during exhaustive chunk testing, immutable source bytes are hash-verified once per process and cached; each run reparses a fresh AST before overlay. A mocked fetch test checks one retrieval, rejection of mismatched blobs and no cached mutable AST.

### Finish-boundary reconciliation

The pinned `ToolParser.get_remaining_unstreamed_args` reads `streamed_args_for_tool`; the xLAM candidate instead updates its independent `streamed_args` list. At a complete single call, the actual pinned helper returns the entire last argument JSON despite the candidate having already emitted it. A local AST replay of that helper on the candidate and then the repair returned a nonempty duplicate suffix versus an empty suffix, respectively. The overlay shares the base ledger rather than maintaining two copies. The portable regression checks list identity and values; the hosted test invokes the actual `DelegatingParser.finalize_generation` and `_append_unstreamed_tool_args` from blob `754362db68fb03b5a6926ae278e154097670d612`, with real protocol objects and synthetic tokenizer IDs. It includes a complete single-call duplicate negative control and three repaired cases across token widths 1, 2, 7 and whole output. Only unrelated reasoning context is stubbed. Full HTTP/SSE server execution and model-tokenizer behavior remain outside this acceptance boundary.
