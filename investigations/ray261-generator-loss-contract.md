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

At head `9b0d4e55196d9a8d8104fb20b742bc8743d62dd3`, the earlier pinned Ray 2.61.0 CI run passed the original two DataOpTask-level cases. The first executor-dispatch case passed on exact PR head `45f7e29f907e436851dd1dbeefab74c8aa56a011`. The joint-failure diagnostic was added in commit `1126d7e130241743c6289ae9a31f9ee04d58fd8f` and awaits exact-head CI. The earlier exact-head runs were [Ray generator contract 51423664030](https://github.com/shai-ar/open-research/actions/runs/51423664030), [Research 51423664048](https://github.com/shai-ar/open-research/actions/runs/51423664048), and [Workspace 51423664035](https://github.com/shai-ar/open-research/actions/runs/51423664035). The initial executor case emitted `terminal_generator_error.executor_errors=1`, `lineage_replay_calls=0`, `reconstruction_attempts=0`; the pending-block ObjectLost control emitted `executor_errors=0`, `lineage_replay_calls=1`, `reconstruction_attempts=1`, and confirmed the handler received the originating task. The new joint-failure assertion is intended to report `pending_block_fault_injected=ObjectLostError` but `pending_block_probe_reads=0`, exposing the missing branch; do not treat it as validated until the latest CI passes. The original run emitted:

- Terminal-error case: `stream_next_result=terminal_generator_ref`, `metadata_fetch_exception=RuntimeError`, `pending_block_ref_retained=true`, `lineage_task_tracked=true`, `lineage_replay_entry=not reached by DataOpTask`.
- Control case: `stream_next_result=StopIteration`, `pending_block_read=ObjectLostError`, `lineage_task_tracked=true`, `lineage_replay_entry=executor can receive ObjectLostError`.

Exact validation: [Ray generator contract 50931054005](https://github.com/shai-ar/open-research/actions/runs/50931054005), [Research 50931054179](https://github.com/shai-ar/open-research/actions/runs/50931054179), and [Workspace 50931054138](https://github.com/shai-ar/open-research/actions/runs/50931054138).

## Interpretation and limitations

The new executor-dispatch case is designed to establish whether the two exception types are actually separated by `process_completed_tasks()` and whether the reconstruction handler is invoked. It spies on the handler rather than executing the full lineage plan. It does **not** prove that every physical worker loss follows this route, successful plan execution, exact-once replay, resource release, or backpressure recovery. CI results must be checked before treating the added assertion as validated. The prior physical-loss experiment remains a failed acceptance gate.

## Root cause and candidate correction

The stream API currently overloads the terminal generator completion ref as the next item after a producer/system failure. `DataOpTask` has already stored the preceding block ref and assumes the next ref is metadata. `InlineMetadataFetcher` then calls `ray.get(pending_meta_ref)` and raises the producer error. `process_completed_tasks()` catches that generic error as an ordinary block failure. The special `ObjectLostError` route only exists in the `StopIteration` branch, where `DataOpTask` directly reads the pending block ref. Consequently, the executor never learns that the pending block itself is lost in the joint-failure case.

A safe upstream correction should not replay every producer exception. It should classify the pair when metadata fetch fails: preserve the original exception if the pending block is readable; propagate a tracked block's `ObjectLostError` to the executor's existing lineage path; and treat a bounded `GetTimeoutError` as unresolved/pending rather than converting it into a replay or an unbounded blocking get. The classification must retain the original producer exception for diagnostics and avoid consuming/emitting the pair twice. This likely belongs in the shared `DataOpTask`/metadata-fetcher boundary (or an explicit stream item/error envelope in Core), not as a blanket retry in the executor. Validate inline and threaded fetchers, tracked and untracked tasks, ordinary user exceptions, ObjectLostError, and bounded timeouts before attempting physical node loss. No upstream change is included here.
