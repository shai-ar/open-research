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

The script uses the real `ObjectRefGenerator._next_sync`, `DataOpTask.on_data_ready`, and `InlineMetadataFetcher`, with a fake Core stream and local ObjectRefs. It exercises three layers of the contract:

1. **Terminal generator error:** yield a block ref, then end the stream with a task-level error. The generator returns its completion ref; DataOpTask consumes it as metadata; the inline fetch raises a generic task error while the original block ref remains pending. The Data executor's ObjectLostError-only replay branch is therefore not reached.
2. **Object-loss control:** yield a block ref, then raise `StopIteration`; make `ray.get(block_ref)` raise `ObjectLostError`. DataOpTask propagates that exception for a lineage-tracked task, which is the executor's replay entry condition.
3. **Executor dispatch and joint-failure case:** pass outcomes through the real `streaming_executor_state.process_completed_tasks()` with minimal fake operator/topology shells. Spy on (but do not execute) `_reconstruct_lost_object`. The baseline now injects two simultaneous facts: the generator completion ref raises a terminal producer error, and the already-yielded pending block independently raises `ObjectLostError` if read. Current `DataOpTask` never probes that block after the metadata-fetch exception, so the executor records one ordinary task error, with zero block-probe reads and zero reconstruction calls. A separate control where the block read itself raises `ObjectLostError` reaches the reconstruction handler exactly once, with the originating task, and increments `num_object_reconstruction_attempts` once.

## Exact-head observation

At head `9b0d4e55196d9a8d8104fb20b742bc8743d62dd3`, the earlier pinned Ray 2.61.0 CI run passed the original two DataOpTask-level cases. The first executor-dispatch case passed on exact PR head `45f7e29f907e436851dd1dbeefab74c8aa56a011`. The joint-failure diagnostic passed on code head `1126d7e130241743c6289ae9a31f9ee04d58fd8f`: [Ray generator contract 51424312281](https://github.com/shai-ar/open-research/actions/runs/51424312281) passed, [Workspace 51424312383](https://github.com/shai-ar/open-research/actions/runs/51424312383) passed, and [Research 51424312417](https://github.com/shai-ar/open-research/actions/runs/51424312417) passed. The earlier exact-head runs were [Ray generator contract 51423664030](https://github.com/shai-ar/open-research/actions/runs/51423664030), [Research 51423664048](https://github.com/shai-ar/open-research/actions/runs/51423664048), and [Workspace 51423664035](https://github.com/shai-ar/open-research/actions/runs/51423664035). The initial executor case emitted `terminal_generator_error.executor_errors=1`, `lineage_replay_calls=0`, `reconstruction_attempts=0`; the pending-block ObjectLost control emitted `executor_errors=0`, `lineage_replay_calls=1`, `reconstruction_attempts=1`, and confirmed the handler received the originating task. The joint-failure assertion reported `pending_block_fault_injected=ObjectLostError`, `pending_block_probe_reads=0`, `executor_errors=1`, `lineage_replay_calls=0`, and `reconstruction_attempts=0`. This is a deterministic confirmation of the missing classification edge, not proof that the physical-loss run follows this exact path. The original run emitted:

- Terminal-error case: `stream_next_result=terminal_generator_ref`, `metadata_fetch_exception=RuntimeError`, `pending_block_ref_retained=true`, `lineage_task_tracked=true`, `lineage_replay_entry=not reached by DataOpTask`.
- Control case: `stream_next_result=StopIteration`, `pending_block_read=ObjectLostError`, `lineage_task_tracked=true`, `lineage_replay_entry=executor can receive ObjectLostError`.

Exact validation: [Ray generator contract 50931054005](https://github.com/shai-ar/open-research/actions/runs/50931054005), [Research 50931054179](https://github.com/shai-ar/open-research/actions/runs/50931054179), and [Workspace 50931054138](https://github.com/shai-ar/open-research/actions/runs/50931054138).

## Interpretation and limitations

The joint-failure executor case passed on code head `1126d7e130241743c6289ae9a31f9ee04d58fd8f`: [Ray generator contract 51424312281](https://github.com/shai-ar/open-research/actions/runs/51424312281), [Research 51424312417](https://github.com/shai-ar/open-research/actions/runs/51424312417), and [Workspace 51424312383](https://github.com/shai-ar/open-research/actions/runs/51424312383) all passed. A later report-string-only code change is being checked separately. The test spies on the reconstruction handler rather than executing the full lineage plan. It does **not** prove that every physical worker loss follows this route, successful plan execution, exact-once replay, resource release, or backpressure recovery. The prior physical-loss experiment remains a failed acceptance gate.

## Root cause and candidate correction

The stream API currently overloads the terminal generator completion ref as the next item after a producer/system failure. `DataOpTask` has already stored the preceding block ref and assumes the next ref is metadata. `InlineMetadataFetcher` then calls `ray.get(pending_meta_ref)` and raises the producer error. `process_completed_tasks()` catches that generic error as an ordinary block failure. The special `ObjectLostError` route only exists in the `StopIteration` branch, where `DataOpTask` directly reads the pending block ref. Consequently, the executor never learns that the pending block itself is lost in the joint-failure case.

A safe upstream correction must not replay every producer exception and must not blindly `ray.get()` a potentially multi-megabyte block merely to inspect its status. The existing inline path raises inside `DataOpTask.on_data_ready`; the default threaded path stores metadata exceptions in `_results` and later surfaces them from `_emit_ready`, where `DeferredEmit` still has the task and block refs but the current failure tuple drops that identity. Therefore a correction must preserve task/block identity through both paths and deliver a typed lost-block signal to the executor's existing reconstruction handler without blocking the scheduling thread or double-emitting the pair.

Preferred design: make the stream protocol distinguish `BLOCK`, `METADATA`, and `TASK_FAILED` outcomes rather than overloading an `ObjectRef` for both metadata and terminal task error. If a protocol change is too large, add a Core-supported, non-materializing object-status/error query that can distinguish a definitively lost block from a pending/reconstructing block. Do not infer loss from `ray.wait` timeout or absent object locations alone; those are not definitive. For the threaded fetcher, classify in its background fetch path using the `DeferredEmit` task/block association, return a structured result (metadata success, retryable-not-ready, lost tracked block, ordinary failure), then let the executor thread route the typed lost-block result into `_reconstruct_lost_object`. Preserve the original producer exception as diagnostic context. For inline mode, use the same classification semantics and exception/result types. Test tracked/untracked tasks, ordinary user exceptions with readable blocks, terminal system errors with lost blocks, Core reconstruction still pending, definitive `ObjectLostError`, ordering, cancellation, and duplicate-emission/resource accounting. Only after these pass should the physical worker-loss test be rerun. No upstream change is included here.
