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

## Ray 2.61.0 job-configuration contract (2026-12-21)

The new `experiments/ray261_lineage_contract.py` lane pins the official Ray 2.61.0 release commit `57eb4449db0fd947ffd304817e4e063bcf7adeb3`. It compares the default job context with the documented `JobConfig(_disable_job_level_lineage_reconstruction=True)` activation path, checks the setting in both driver and worker contexts, and verifies exact output from a deterministic read/map/`take_all()` pipeline (64 rows, four blocks). The workflow installs `ray[data]==2.61.0`, runs `pip check`, records the resolved environment, and executes the smoke test on Python 3.11.

This is a release-configuration and supported-pipeline acceptance test only. It does not inject a lost Ray Data block, prove automatic lineage reconstruction, compare object-store pressure, or measure performance. Those remain explicit gates. In particular, the official documentation states that Ray Data reconstruction is experimental and off by default, disables Ray Core reconstruction for the job, and excludes aggregations and all-to-all operations; it also warns that end-to-end runtime can increase because reconstruction obeys Data backpressure and may replay from the first stage.

Primary references:
- [Ray 2.61.0 release](https://github.com/ray-project/ray/releases/tag/ray-2.61.0), published 2026-12-05; signed release commit `57eb4449db0fd947ffd304817e4e063bcf7adeb3`.
- [Ray Data fault-tolerance documentation](https://docs.ray.io/en/latest/data/fault-tolerance.html), current 2.61.0 documentation, including activation, supported pipeline and failure semantics.

## Exact-head verification — 2026-12-21

At exact branch head `f5943ad930d833d872d50c66a33b733a2cbfd26a`, [Ray boundary workflow run 50705386375](https://github.com/shai-ar/open-research/actions/runs/50705386375) completed successfully:

- Regression job: passed.
- Ray 2.61.0 contract job: passed; the installed release reported commit `57eb4449db0fd947ffd304817e4e063bcf7adeb3`, default reconstruction disabled, job-configured driver and worker flags both true, and exact 64-row/four-block outputs for both baseline and configured pipelines.
- Base pinned Ray runtime: passed.
- Candidate pinned Ray runtime: passed, including all 18 upstream lineage unit cases and the isolated Core worker-loss probe. Two 2 MiB objects were confirmed resident only on the removed worker; the retryable output was reconstructed byte-for-byte on a distinct replacement node, while the non-retryable output surfaced `ObjectReconstructionFailedError` (an `ObjectLostError` subtype).

[Research suite 50705386283](https://github.com/shai-ar/open-research/actions/runs/50705386283) passed unittest discovery and execution-hook tests; production discovery was correctly skipped on the PR. [Workspace integration 50705386273](https://github.com/shai-ar/open-research/actions/runs/50705386273) passed its regression test and both initial and idempotent second synchronization.

These results validate the new configuration smoke and existing Ray Core loss control. They do **not** demonstrate Ray Data's own lost-block reconstruction: the node-loss test runs Ray Core object reconstruction separately from the Ray Data lineage feature. The 2.61.0 supported-pipeline test has no injected fault. Do not compare the two pipeline elapsed times; the small sequential runs are affected by warmup and are not a benchmark.

Next acceptance increment: inject a lost Ray Data block after a supported read/map output has been materialized but before downstream consumption. Compare default Core reconstruction with job-configured Ray Data reconstruction using identical input and concurrency. Capture reconstruction task counts, output rows/bytes, elapsed time, task/resource timeline and peak object-store use. Retain unsupported aggregation and unavailable read-input negative controls. If deterministic block-loss injection cannot be achieved on CPU, record the exact blocker and keep this lane at configuration-smoke status; do not infer full recovery from successful configuration propagation.
