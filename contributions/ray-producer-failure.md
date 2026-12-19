# Ray #68902 — metadata producer failure at task completion

[Issue #68902](https://github.com/ray-project/ray/issues/68902) overlaps [PR #68903](https://github.com/ray-project/ray/pull/68903) and related #68477. This independently compares the existing upstream proposal against its pinned base, not a competing implementation.

The experiment loads blob-verified unmodified `ThreadedMetadataFetcher.emit_ready`, `fire_done_callbacks`, `DataOpTask.mark_done`, and the candidate `drain_on_metadata_task_error` AST bodies. Controlled task/ref/error fixtures represent an already drained task with one pending metadata result. No Ray runtime, object store or background fetch thread is started.

- Baseline routes the producer exception as a block failure, then calls the done callback with no error.
- Candidate preserves the original error in the done callback and surfaces it once from the completion path; replay does not fire it again.
- Foreign task errors, lineage-recoverable errors, and non-producer exceptions do not enter the newly introduced producer-drain path.
- The controlled fixture deliberately does not implement executor-level reconstruction or budget accounting.

Four local tests passed on CPython 3.12.16 on 2026-12-18; [raw transcript](../experiments/results/ray-metadata-failure-2026-12-18.txt). Reproduce with `python3 experiments/ray_metadata_failure.py -v`; offline supply the four named source files through `--source-dir`. Source pins include upstream base 85a0b259cea3e7b14a1596f6c0781b0bc28154f1 and proposal e2ef133729ff5a3c6979776b2c2646e9c882e89a.

Full Ray Data runtime, real object loss, failure counters, pandas serialization, and lineage reconstruction remain untested. Ray maintainer coordination and full CI are required before any upstream action. No upstream writes.

## Additional lineage and object-loss verification (2026-12-19)

The candidate is still open. The dedicated hosted runtime now checks the exact candidate overlay before executing the full upstream lineage unit file at blob `244f7d913f4d6ab484f0d6b1c27f34608d75b743` via pinned pytest. This retains the upstream test's controlled metadata references and stubbed physical reconstruction, including the combined RayTaskError/ObjectLostError path. A separate bounded local Ray cluster probe checks actual Core object-store loss and re-execution: start head and worker, prove both 2 MiB outputs reside only on the worker, remove that worker, add a replacement, verify the retryable output is reconstructed byte-for-byte on the new node and the non-retryable output raises a genuine ObjectLostError. This tests Core independently of Ray Data; it is not evidence that the full distributed Data executor automatically reconstructs the failed metadata path. No full-cluster deployment or upstream writes.
