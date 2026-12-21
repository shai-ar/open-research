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

At this point, the release-configuration sub-lane was only a supported-pipeline smoke test; it did not inject a lost Ray Data block or prove automatic reconstruction. The later exact-head section records the subsequent upstream replay and unavailable-input controls. Physical worker loss, object-store pressure, resource accounting and performance remain separate gates. In particular, the official documentation states that Ray Data reconstruction is experimental and off by default, disables Ray Core reconstruction for the job, and excludes aggregations and all-to-all operations; it also warns that end-to-end runtime can increase because reconstruction obeys Data backpressure and may replay from the first stage.

Primary references:
- [Ray 2.61.0 release](https://github.com/ray-project/ray/releases/tag/ray-2.61.0), published 2026-12-05; signed release commit `57eb4449db0fd947ffd304817e4e063bcf7adeb3`.
- [Ray Data fault-tolerance documentation](https://docs.ray.io/en/latest/data/fault-tolerance.html), current 2.61.0 documentation, including activation, supported pipeline and failure semantics.

## Exact-head verification — Ray 2.61.0 replay and unavailable-input controls (2026-12-21)

Code head `4634d45cd9c70cda7e669962c0cc1c0ea13bdf2a` passed [Ray boundary workflow 50707271729](https://github.com/shai-ar/open-research/actions/runs/50707271729), [Workspace 50707271587](https://github.com/shai-ar/open-research/actions/runs/50707271587), and [Research suite 50707271615](https://github.com/shai-ar/open-research/actions/runs/50707271615). All required jobs passed; production discovery was correctly skipped on the PR.

The Ray 2.61.0 lane:
- Verified the installed wheel and upstream source checkout at `57eb4449db0fd947ffd304817e4e063bcf7adeb3`; the immutable upstream test blob was `a3651eac4ca306bad28b72e8a240da67b83db46a`.
- Verified the installed wheel remained first on `ray` and `ray.data` package paths while upstream test/fixture modules were resolved from the immutable source checkout.
- Passed 13 selected upstream tests (21 deselected) in 10.74s: default-off behavior; `iter_batches` replay after zero and one successful output reads; two lost child outputs sharing one seed; preserve-order disabling; unsupported limit, union, count and strict-repartition plans; and lost-child recovery across four graph shapes. Assertions verify each expected row exactly once and expected reconstruction-attempt counts.
- Ran an additional unavailable-read negative control with job-level Data reconstruction enabled. The file was created before dataset planning, removed before `take_all()`, and surfaced as `RayTaskError(FileNotFoundError)`; the spy on `LineageTracker.register_task_failed` recorded **zero** reconstruction-plan attempts. The runner reports `{"input_deleted_after_plan":true,"lineage_reconstruction_attempts":0,"unavailable_read_error":"RayTaskError(FileNotFoundError)"}`.
- The same job passed the 64-row/four-block config contract (default false; configured driver and worker true), pinned base/candidate runtime, 18 upstream lineage unit cases and separate real Core two-node 2 MiB object-loss recovery. Core non-retriable output raised `ObjectReconstructionFailedError`.

The upstream fixture injects `ObjectLostError` at `DataOpTask.on_data_ready`, validating Ray Data-managed replay. This is not a physical Ray Data worker/node failure: no worker is killed and no object store is corrupted. The lane does not yet measure resource-accounting/backpressure behavior, peak object-store use, retry cost or end-to-end latency. The separate Core node-loss probe remains a Core result, not evidence of Data-managed physical node-loss recovery.

Next acceptance increment: investigate whether a physical worker/object-store loss can be induced safely in a small Ray Data CPU cluster. Compare baseline and job-configured reconstruction using identical inputs and concurrency; capture producer replay counts, output rows/bytes, task/resource timeline, backpressure and peak object-store use. If physical Data worker loss cannot be safely or deterministically induced on CPU, record the exact mechanism and required cluster capability. Keep the distinction between deterministic injected-error replay and physical failure explicit.

Primary references:
- [Ray 2.61.0 release](https://github.com/ray-project/ray/releases/tag/ray-2.61.0), published 2026-12-05; signed release commit `57eb4449db0fd947ffd304817e4e063bcf7adeb3`.
- [Ray Data fault-tolerance documentation](https://docs.ray.io/en/latest/data/fault-tolerance.html), current 2.61.0 documentation.
- [Upstream Ray Data lineage reconstruction tests](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/data/tests/test_lineage_reconstruction.py), immutable test blob `a3651eac4ca306bad28b72e8a240da67b83db46a`.


## Lifecycle correction — post-materialization Core retrieval control (2026-12-21)

The earlier physical-loss experiment removed the producer node only after `.materialize()` had returned. That call completes the streaming Data execution before returning; the subsequent `take_all()` resolves already-materialized object references and does not exercise the active `DataOpTask.on_data_ready` replay boundary. Exact-head run [50763635806](https://github.com/shai-ar/open-research/actions/runs/50763635806) confirmed the distinction: after victim-node removal and replacement-node registration, `take_all()` raised `ObjectReconstructionFailedError` with `object_reconstruction_enabled=False`. This is a Core retrieval/durability result, not evidence that the Data replay handler was entered or failed.

The runner now treats that result as an explicit negative control: it requires the expected Core retrieval exception and zero `LineageTracker.register_task_failed` notifications. It reports `data_managed_replay_observed=false`; it does not claim successful Data-managed physical worker-loss recovery. The independent Core node-loss probe remains a Core result. Active Data-managed replay is established only for the pinned upstream injected-`ObjectLostError` boundary tests.

The next valid physical Data experiment must induce object loss while the streaming executor is still active and before it completes task-output processing. It must observe the live `DataOpTask`/lineage state at the loss boundary, then verify the failure notification, resubmission, exact-once output, and resource/backpressure accounting. Until that is demonstrated, physical Data worker-loss reconstruction remains an open gate and this PR remains draft.


## Exact-head lifecycle-control verification (2026-12-21)

Code head `16b10e5c7ddeb1a9bb6c80839178331ebcf7dbe8` passed [Ray boundary workflow 50764257526](https://github.com/shai-ar/open-research/actions/runs/50764257526), [Workspace 50764257500](https://github.com/shai-ar/open-research/actions/runs/50764257500), and [Research suite 50764257572](https://github.com/shai-ar/open-research/actions/runs/50764257572).

- The pinned Ray 2.61.0 upstream selection passed 13 tests (21 deselected) in 9.36s.
- The unavailable-input negative control raised `RayTaskError(FileNotFoundError)` with zero lineage reconstruction attempts.
- The post-materialization Core control proved two output blocks (1,049,595 bytes each) were resident only on the victim node, removed that node, observed the replacement join, then required `ObjectReconstructionFailedError` on retrieval with **zero** Data lineage failure notifications. The recorded result explicitly sets `data_managed_replay_observed=false`.
- The pinned base/candidate producer tests, 18 upstream lineage unit tests, and separate Core two-node worker-loss reconstruction all passed. These remain separate from physical Data-managed worker-loss recovery.

This corrects the earlier acceptance interpretation: the failure after materialization was a Core retrieval result, not a failed Data replay attempt. The physical Data executor loss experiment remains unproven and the PR remains draft.
