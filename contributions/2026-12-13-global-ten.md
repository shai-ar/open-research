# Global contribution candidates — 2026-12-13

Ranked by CPU feasibility, reliability impact and fit. Source: public upstream issue listings retrieved 2026-12-13. These are reported problems, not independently reproduced defects. Assignment, overlapping PRs, exact source revision and contribution rules remain mandatory gates before upstream submission.

1. [ray-project/ray#68973](https://github.com/ray-project/ray/issues/68973) — **Bound retry jitter**. Acceptance experiment: Inject deterministic random extremes; assert delay never exceeds cap. Status: candidate, upstream verification pending.
2. [vllm-project/vllm#73717](https://github.com/vllm-project/vllm/issues/73717) — **Eliminate accidental long test wait**. Acceptance experiment: Verify patch target and assert no real wait. Status: candidate, upstream verification pending.
3. [vllm-project/vllm#73786](https://github.com/vllm-project/vllm/issues/73786) — **Reject duplicate shard keys**. Acceptance experiment: Synthetic conflicting shard index; reject ambiguity. Status: candidate, upstream verification pending.
4. [ray-project/ray#68902](https://github.com/ray-project/ray/issues/68902) — **Propagate producer failure**. Acceptance experiment: Inject metadata producer exception; assert task fails. Status: candidate, upstream verification pending.
5. [ray-project/ray#68936](https://github.com/ray-project/ray/issues/68936) — **Prevent stale checkpoint reporting**. Acceptance experiment: Restart with new attempt identity; reject previous checkpoint. Status: candidate, upstream verification pending.
6. [ray-project/ray#68958](https://github.com/ray-project/ray/issues/68958) — **Restore adaptive KL state**. Acceptance experiment: Compare uninterrupted and restored coefficient. Status: candidate, upstream verification pending.
7. [vllm-project/vllm#73745](https://github.com/vllm-project/vllm/issues/73745) — **Recover collective RPC failures**. Acceptance experiment: Simulate bounded queue and stale replies; assert progress. Status: candidate, upstream verification pending.
8. [vllm-project/vllm#73621](https://github.com/vllm-project/vllm/issues/73621) — **Preserve streamed tool arguments**. Acceptance experiment: Split JSON across token chunks; assert complete parse. Status: candidate, upstream verification pending.
9. [ray-project/ray#68908](https://github.com/ray-project/ray/issues/68908) — **Honor string include_paths**. Acceptance experiment: Compare string and documented option behavior. Status: candidate, upstream verification pending.
10. [ray-project/ray#68978](https://github.com/ray-project/ray/issues/68978) — **Refresh streaming schemas**. Acceptance experiment: Run two epochs with changed schema; assert current metadata. Status: candidate, upstream verification pending.

## Delivery protocol
Pin upstream SHA; check assignment and linked PRs; read contribution rules; reproduce on isolated CPU where feasible; preserve raw logs; test minimal patch against baseline; document limitations; prepare reviewed upstream proposal. No upstream writes. First target: retry jitter cap, then test wait and checkpoint provenance. Do not label synthetic models as upstream reproductions.
