# Ray #68936 — checkpoint provenance after restart

**Disposition: resolved upstream.** [Ray #69032](https://github.com/ray-project/ray/pull/69032) merged at [03384c47](https://github.com/ray-project/ray/commit/03384c47b42c5a2aa812f7abd7dcc9a868ba18af) after maintainer review. No competing patch or upstream submission is proposed.

## Independent comparative CPU regression

The harness executes the actual unmodified `RayTrainReportCallback.on_save` AST from the merge's parent (789ae77a3dcaf8d87f2a7359b05219b5d89db0f1) and the merged revision. It uses the actual `get_last_checkpoint` implementation from Transformers v5.11.0 (e7b5b964e6f64923f2770208178f3ed367978895), including its prefix and regex. Every source file is checked against its Git blob SHA before extraction; no project packages or GPU are needed. Real temporary directories and file copies are exercised. Only Ray's distributed report/checkpoint boundary is adapted.

| Scenario | Parent | Merged fix |
|---|---|---|
| Restart, current step 2 and stale step 8 | Copies step 8 | Copies step 2 and local rank shard |
| No current step, stale step 8 | Copies stale checkpoint | Reports no checkpoint |
| Missing output directory | FileNotFoundError | Reports metrics, no checkpoint |
| Empty existing directory | No checkpoint | No checkpoint |
| Current step path is regular file | No checkpoint | No checkpoint |
| output_dir=None | Not tested | No checkpoint |

All six tests passed locally on CPython 3.12.16 on 2026-12-18, including metric precedence and exactly one report on successful paths. Raw test transcript: [provenance test](../experiments/results/ray-checkpoint-provenance-2026-12-18.txt).

Reproduce online: `python3 experiments/ray_checkpoint_provenance.py -v`. Offline: fetch the three pinned sources in the script as `before.py`, `after.py`, and `trainer_utils.py`; pass `--source-dir /path/to/sources`. The workflow is read-only and has no credential persistence. No upstream source is vendored.

## Limitations and review

The boundary regression confirms the behavior of the merged upstream fix, not distributed Ray Train, DeepSpeed/FSDP shard aggregation, shared-directory races, or stale data at the same step. Those require real runtime integration tests. This is supplementary reproducibility evidence, not a local replacement for the upstream fix. Ray's [contribution rules](https://github.com/ray-project/ray/blob/03384c47b42c5a2aa812f7abd7dcc9a868ba18af/CONTRIBUTING.md) require code-owner feedback and full CI for an upstream patch. No external writes or changes to deployment.
