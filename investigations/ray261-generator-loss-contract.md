# Ray 2.61.0 generator terminal-error routing contract

## Purpose

This is a deterministic, non-destructive source/runtime contract for the unresolved Ray Data physical-loss boundary in issue [#31](https://github.com/shai-ar/open-research/issues/31) and draft PR [#13](https://github.com/shai-ar/open-research/pull/13). It does not change PR #13, modify Ray upstream, kill a worker/node, or claim that Data-managed replay succeeds.

## Pinned implementation

- Ray release: **2.61.0**
- Exact upstream commit: [`57eb4449db0fd947ffd304817e4e063bcf7adeb3`](https://github.com/ray-project/ray/tree/57eb4449db0fd947ffd304817e4e063bcf7adeb3)
- `python/ray/_private/object_ref_generator.py:346-378`: when the stream reports end-of-stream and `ray.get(generator_ref)` raises, `ObjectRefGenerator._next_sync` sets `_generator_task_raised` and returns the generator completion ref as the next stream item.
- `python/ray/data/_internal/execution/interfaces/physical_operator.py:367-406`: `DataOpTask.on_data_ready` treats a non-nil second ref as metadata. Its pending-block `ray.get` / `ObjectLostError` path is entered only when the generator raises `StopIteration`.
- `python/ray/data/_internal/execution/streaming_executor_state.py:1000-1024`: the executor routes `ObjectLostError` into `_reconstruct_lost_object`; generic exceptions are recorded as block errors.

## Reproduction

The workflow installs the exact Ray Data 2.61.0 CPU release and runs:

```bash
python experiments/ray261_generator_loss_contract.py
```

The script uses the real `ObjectRefGenerator._next_sync`, `DataOpTask.on_data_ready`, and `InlineMetadataFetcher`, with a fake Core stream and local ObjectRefs. It exercises two cases:

1. **Terminal generator error:** yield a block ref, then end the stream with a task-level error. The generator returns its completion ref; DataOpTask consumes it as metadata; the inline fetch raises a generic task error while the original block ref remains pending. The Data executor's ObjectLostError-only replay branch is therefore not reached.
2. **Object-loss control:** yield a block ref, then raise `StopIteration`; make `ray.get(block_ref)` raise `ObjectLostError`. DataOpTask propagates that exception for a lineage-tracked task, which is the executor's replay entry condition.

## Exact-head observation

At head `9b0d4e55196d9a8d8104fb20b742bc8743d62dd3`, the pinned Ray 2.61.0 CI run passed and emitted:

- Terminal-error case: `stream_next_result=terminal_generator_ref`, `metadata_fetch_exception=RuntimeError`, `pending_block_ref_retained=true`, `lineage_task_tracked=true`, `lineage_replay_entry=not reached by DataOpTask`.
- Control case: `stream_next_result=StopIteration`, `pending_block_read=ObjectLostError`, `lineage_task_tracked=true`, `lineage_replay_entry=executor can receive ObjectLostError`.

Exact validation: [Ray generator contract 50931054005](https://github.com/shai-ar/open-research/actions/runs/50931054005), [Research 50931054179](https://github.com/shai-ar/open-research/actions/runs/50931054179), and [Workspace 50931054138](https://github.com/shai-ar/open-research/actions/runs/50931054138).

## Interpretation and limitations

This establishes the exception-routing mismatch in the pinned Python implementation. It does **not** prove that every physical worker loss follows this route, does not run the executor's complete reconstruction plan, and does not demonstrate exact-once replay, resource release, or backpressure recovery. The prior physical-loss experiment remains a failed acceptance gate.

A candidate upstream design would distinguish the terminal generator completion ref from a block-metadata ref and, when a block ref is already pending, inspect that block's availability before treating the terminal task error as an ordinary producer failure. Any upstream change must preserve the ordinary application-exception path when the already-yielded block is still available, and must be validated against the pinned upstream lineage suite plus real physical loss. No upstream change is included here.
