# Ray Data lineage error classification: release-to-main contract

**Research date:** 2026-12-23  
**Baseline release:** Ray 2.61.0, signed release commit `57eb4449db0fd947ffd304817e4e063bcf7adeb3` (2026-12-05)  
**Moving source snapshot:** `ray-project/ray` master at `a7bbc0e0119af044d6acee623cffd6b9804768bf` (2026-12-23 18:55:39 UTC). The `physical_operator.py` blob is `88c3c8e823863df767fbcb80f5e650c4eda53838`, unchanged from the earlier `da8b5fd50923191a916f9addcf70d4ba8171cfdb` snapshot. The cited commit is a repository snapshot identifier, not a claim that this commit changed that file.

## Engineering question

Which producer failures should enter Ray Data's lineage-reconstruction path, and which should be treated as terminal task errors? This boundary matters because a metadata-reference error can occur after a valid block reference has already been yielded. A generic task error, a lost object, and an unavailable actor are not interchangeable recovery signals.

## Primary-source findings

1. **Ray 2.61.0 introduced experimental Ray Data lineage reconstruction, disabled by default.** The release notes describe replay of lost block lineage under Ray Data resource accounting and backpressure. Enable it through `JobConfig(_disable_job_level_lineage_reconstruction=True)`; this disables Ray Core lineage reconstruction for that job. The official documentation says to verify the effective setting through `DataContext.get_current().enable_ray_data_reconstruction`, and warns that unsupported operators/datasets do not receive this recovery path.
   - [Ray 2.61.0 release](https://github.com/ray-project/ray/releases/tag/ray-2.61.0)
   - [Ray Data fault-tolerance documentation](https://docs.ray.io/en/latest/data/fault-tolerance.html)

2. **The current master physical-operator implementation makes the recoverable-error predicate explicit.** In `python/ray/data/_internal/execution/interfaces/physical_operator.py`, `is_data_lineage_recoverable_error` returns false for `ActorUnavailableError` and true for `ObjectLostError` or `RayActorError`. Its docstring explains the distinction: temporary actor unavailability is retried by Core under the actor-only default; a declared actor death becomes `ActorDiedError` and is eligible for Data lineage reconstruction.
   - [Pinned moving-source snapshot](https://github.com/ray-project/ray/blob/da8b5fd50923191a916f9addcf70d4ba8171cfdb/python/ray/data/_internal/execution/interfaces/physical_operator.py)
   - [Ray Core object fault tolerance](https://docs.ray.io/en/latest/ray-core/fault_tolerance/objects.html)

3. **Producer metadata completion is a separate failure boundary.** Ray PR [#68903](https://github.com/ray-project/ray/pull/68903), open at exact head `088ae864edce86ef096cafb5f028bf3cfe14a3f1` when checked on 2026-12-23, reports producer exceptions from the metadata reference at task completion. The experiment now pins this exact PR head (not its earlier `e2ef133729ff5a3c6979776b2c2646e9c882e89a` predecessor): `physical_operator.py` blob `ddab55c7e02c82b7245296347675c3683323d12d` and `metadata_fetcher.py` blob `97593bb3f49867bfb30c2584ee9f7c5d5767a3cc`. The physical-operator file changed between the two revisions; the metadata-fetcher blob did not. The upstream PR currently exposes only a successful DCO check in the read-only status/check-run inspection; no upstream CI result is inferred from that status. Its description covers inline, threaded and synchronous-size-fallback fetch paths, preserves tracked recoverable losses, and reports local tests on Python 3.12. This is maintainer/contributor-reported evidence, not an independently reproduced result in this repository. Related PR [#68477](https://github.com/ray-project/ray/pull/68477) merged on 2026-12-20 at `bcbe0065b6589a1cff01531ec11a9d09540faae9` and addresses repeated accounting of skipped metadata failures.

## Required internal acceptance matrix

Keep the pinned 2.61.0 release experiment separate from current-master behavior. Do not copy current-master predicates into a release test without proving they exist in the pinned source.

| Failure class | Expected classification to test | Required observable |
|---|---|---|
| `ObjectLostError` for a lineage-tracked output | Recoverable | One Data lineage failure registration and one reconstruction plan |
| `RayActorError` / declared actor death | Recoverable | Data lineage path entered; no duplicate completion |
| `ActorUnavailableError` during Core retry | Not yet terminal/recoverable | No premature Data lineage plan; Core retry remains observable |
| Generic `RayTaskError` from producer metadata completion | Terminal producer failure unless it wraps a recognized recoverable loss | Original cause reaches completion exactly once |
| Cross-task metadata reference | Reject as ownership mismatch | No foreign task completion or replay |
| Incomplete metadata fetch | Pending, not terminal | Pair remains pending and is retried without consuming a second error-budget event |

For each case, record the immutable Ray source revision, fetcher mode (inline, threaded, synchronous size fallback), task/lineage identity, effective job configuration, task completion callback count, failed-task/error-budget counters, replay-plan count, and emitted row IDs. Preserve a valid earlier block before the terminal error and assert exactly-once row coverage.

## Reproduction and acceptance criteria

The repository's existing pinned experiment is under [PR #13](https://github.com/shai-ar/open-research/pull/13); the deterministic generator terminal-error contract is merged in [PR #65](https://github.com/shai-ar/open-research/pull/65). Start with their pinned test commands and fixtures rather than introducing a second competing implementation.

Acceptance requires:

- exact source and wheel revisions recorded and hash-verified;
- all failure classes above exercised on the release baseline, with current master treated as a separate comparison;
- no swallowed or duplicated completion callback;
- a real Data executor replay test that keeps the executor active while the tracked output is lost;
- exact-once output rows, replacement-node evidence and resource/backpressure observations for the physical-loss case.

The current repository evidence does **not** meet the last three physical-replay requirements. The earlier post-materialization Core retrieval failure is not a Data executor replay failure; injected `ObjectLostError` unit tests are not physical worker-loss evidence.

## Enterprise relevance and trade-offs

For distributed feature pipelines, training-data preparation and batch inference, retry classification controls both correctness and cluster cost. Treating a transient actor-unavailable signal as terminal can create unnecessary failed-task budget consumption; treating an unrecoverable producer error as a lost object can trigger pointless replay. Data-managed replay is designed to respect executor resource accounting and backpressure, but can increase end-to-end latency because reconstruction work waits for capacity and may rerun upstream transformations. Deterministic, side-effect-free transformations are therefore essential; external writes must not be replayed without an idempotency boundary.

## Exact upstream PR-head reproduction — 2026-12-23

The existing base-versus-candidate experiment was refreshed to the current head of [Ray PR #68903](https://github.com/ray-project/ray/pull/68903), `088ae864edce86ef096cafb5f028bf3cfe14a3f1`, rather than the earlier first-commit snapshot `e2ef133729ff5a3c6979776b2c2646e9c882e89a`. The current `physical_operator.py` blob changed to `ddab55c7e02c82b7245296347675c3683323d12d`; `metadata_fetcher.py` remains `97593bb3f49867bfb30c2584ee9f7c5d5767a3cc`. Both files are checked by Git blob SHA before the candidate overlay.

Exact tested repository code SHA: `b01cb46e1dca3036455c65dc4737af9c47e0508a`.

- Candidate runtime [51426992215](https://github.com/shai-ar/open-research/actions/runs/51426992215), job `identity (candidate)` [158909783675](https://github.com/shai-ar/open-research/actions/runs/51426992215/job/158909783675): passed on the exact current upstream PR head.
- Base runtime, same workflow, job `identity (base)` [158909784328](https://github.com/shai-ar/open-research/actions/runs/51426992215/job/158909784328): passed its baseline characterization.
- Research [51426992293](https://github.com/shai-ar/open-research/actions/runs/51426992293): passed full repository and execution-hook tests; scheduled discovery was skipped on the PR.
- Workspace [51426992325](https://github.com/shai-ar/open-research/actions/runs/51426992325): passed synchronization.

The baseline reproduced the defect in all three modes: inline and synchronous-size-fallback surfaced the producer `RayTaskError(ValueError)` but left the task unfinished with no completion callback and pending refs; threaded mode finished the task with a success callback (`error=None`) while retaining one fetcher failure. The candidate preserved row `[1]`, finished the task, cleared pending refs, and delivered exactly one completion callback carrying `RayTaskError(ValueError)` in inline, threaded and synchronous-size-fallback modes. Cross-task metadata ownership was rejected; wrapped `ObjectLostError` and `RayActorError` remained on the recoverable path rather than being drained as ordinary producer errors.

This is an isolated CPU reproduction against a Ray 3.0.0.dev0 base wheel at commit `85a0b259cea3e7b14a1596f6c0781b0bc28154f1` with the exact upstream PR candidate overlaid. It validates the metadata-completion classification change only. It does not validate merge or upstream CI for #68903, physical worker loss, full Ray Data replay, resource/backpressure accounting, or exactly-once effects. No upstream files were modified.

## Limitations

This note is a source comparison and test plan, not a new Ray runtime reproduction, upstream contribution, performance benchmark, or production-readiness assessment. The upstream PR's local test results are attributed to its description. Current master is a moving development branch; the release baseline remains the compatibility target for PR #13.
