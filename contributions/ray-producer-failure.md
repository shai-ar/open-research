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

## Exact-head verification — Ray 2.61.0 and Data-managed fault injection (2026-12-21)

The release contract and upstream integration runner were validated at code head `f222851d13a85b070540a88f217c2ff455054c13` by [Ray boundary workflow 50706815213](https://github.com/shai-ar/open-research/actions/runs/50706815213). All four jobs passed: regression, base runtime, candidate runtime and the Ray 2.61.0 contract/integration lane.

- The installed wheel reported Ray `2.61.0` at commit `57eb4449db0fd947ffd304817e4e063bcf7adeb3`; the baseline context kept reconstruction disabled, and `JobConfig(_disable_job_level_lineage_reconstruction=True)` enabled it in both driver and worker contexts. Both baseline and configured read/map pipelines returned exactly 64 rows over four blocks.
- The workflow cloned the immutable upstream `ray-2.61.0` tag and verified source commit `57eb4449db0fd947ffd304817e4e063bcf7adeb3` plus test blob `a3651eac4ca306bad28b72e8a240da67b83db46a`.
- `experiments/ray261_lineage_integration.py` verified that the installed wheel remained first on `ray` and `ray.data` package paths while the upstream test and fixture modules were resolved from the immutable source checkout. It then ran 13 selected upstream tests: **13 passed, 21 deselected in 10.89s**.
- The selected cases include default-off behavior; `iter_batches` recovery after zero and one successful output reads; two lost child outputs sharing one seed; preserve-order disabling; unsupported limit, union, count and strict-repartition plans; and lost-child recovery across four graph shapes. Assertions verify each expected row exactly once and the expected reconstruction-attempt counts.
- The upstream test fixture injects `ObjectLostError` at `DataOpTask.on_data_ready` (the Data executor's output-read boundary). This validates the actual Ray Data lineage replay path against the installed release, unlike the separate Core node-loss probe.

[Workspace integration 50706815264](https://github.com/shai-ar/open-research/actions/runs/50706815264) passed its regression test and both initial and idempotent second synchronization. [Research suite 50706815292](https://github.com/shai-ar/open-research/actions/runs/50706815292) passed unit and execution-hook tests; production discovery was correctly skipped on the PR.

This is meaningful Data-managed replay evidence, but it is **not** a physical Ray Data worker/node-loss test. The injected error is a deterministic `ObjectLostError`, not a killed worker or corrupt object store. The lane does not yet measure resource-accounting/backpressure behavior, peak object-store use, retry cost or end-to-end latency. The unavailable-read-input negative control is also still open. The earlier real two-node Core test remains separate and must not be presented as Data-managed physical node-loss recovery.

Next acceptance increment: add an unavailable read-input negative control that verifies the original `FileNotFoundError` surfaces without opening a lineage reconstruction plan. Then investigate whether a physical worker/object-store loss can be induced safely in a small Ray Data CPU cluster, with identical baseline/candidate inputs and captured producer replay counts, output rows/bytes, task/resource timeline and peak object-store use. Keep the scope bounded; do not infer production recovery from the injected-error test.

Primary references:
- [Ray 2.61.0 release](https://github.com/ray-project/ray/releases/tag/ray-2.61.0), published 2026-12-05; signed release commit `57eb4449db0fd947ffd304817e4e063bcf7adeb3`.
- [Ray Data fault-tolerance documentation](https://docs.ray.io/en/latest/data/fault-tolerance.html), current 2.61.0 documentation.
- [Upstream Ray Data lineage reconstruction tests](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/data/tests/test_lineage_reconstruction.py), immutable test blob `a3651eac4ca306bad28b72e8a240da67b83db46a`.

