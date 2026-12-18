# Recovery and comparative CPU evidence — 2026-12-18

## Production recovery

- Incident: [failed scheduled run 50151191925](https://github.com/shai-ar/open-research/actions/runs/50151191925), GH013 protected-main write rejection; ruleset 29387676 remains enforced.
- Correction: [PR #24](https://github.com/shai-ar/open-research/pull/24), merged revision [7ba1a7d](https://github.com/shai-ar/open-research/commit/7ba1a7db1c0a5944032e74c0fc6d838a09c7311d). Exact-head [research CI](https://github.com/shai-ar/open-research/actions/runs/50284420248) and [workspace CI](https://github.com/shai-ar/open-research/actions/runs/50284420215) passed.
- Separate [data branch](https://github.com/shai-ar/open-research/tree/research-state/state); no main protection bypass.
- [Watchdog run 50284538548](https://github.com/shai-ar/open-research/actions/runs/50284538548), attempt 1, succeeded and dispatched the first overdue slot, 2026-12-11 17:12 Europe/Amsterdam.
- [Discovery run 50284578820](https://github.com/shai-ar/open-research/actions/runs/50284578820), attempt 1, succeeded. The committed receipt references [checkpoint 88dc6f7](https://github.com/shai-ar/open-research/commit/88dc6f7322b303dab2b0ce932ba05b981dc29ff7); independent readback confirmed state complete for all four configured repositories, report content equal to that checkpoint, data-branch ancestry, and successful fresh-code test step.
- Discovery attempt 2 succeeded, with the data-branch head unchanged at `108d570f2cf1d087264e3329cb974bff0bef4c9e` before and after the replay. The report, receipt, CI reference and intent were unchanged.
- Watchdog attempt 2 succeeded and advanced to the next overdue slot, 2026-12-11 20:12; [discovery run 50285057996](https://github.com/shai-ar/open-research/actions/runs/50285057996) succeeded, leaving one daily report and separate slot receipts. The watchdog therefore did not redispatch the previously verified first slot.

Watchdog attempts 3 and 4 also succeeded. [December 11 21:12](https://github.com/shai-ar/open-research/actions/runs/50285694162) and [December 12 17:12](https://github.com/shai-ar/open-research/actions/runs/50285918948) completed. The watchdog now also reconciles after successful main production discovery completion, so it can process overdue slots serially ahead of the next hourly fallback. Failed or PR runs do not trigger recovery chaining.

Historical checkpoints were reconstructed using fresh issue discovery, not retroactively observed December 11 issue snapshots. Older backlogs still require reconciliation; this is not evidence that every scheduled slot completed at its originally planned time.

## Hosted fault canary

The dedicated `research-recovery-smoke` branch contains synthetic canary records only. The new GitHub workflow executes three subprocess hard exits (before effects, after report publication, after receipt publication), then switches to a separate fresh hosted runner and verifies durable recovery and no additional writes on replay. The production branch remains untouched. The local equivalent passed: exit codes 17/18/19, 1/2/3 surviving records, 2/1/0 additional recovery writes, zero replay writes. Hosted [fault canary run 50285779292](https://github.com/shai-ar/open-research/actions/runs/50285779292) **passed** after PR #26 merged at `9c1193b91707081d06c7192b8075f0d2fade757e`. Separate hosted [inject job 155103241276](https://github.com/shai-ar/open-research/actions/runs/50285779292/job/155103241276) and [fresh-runner resume job 155103437445](https://github.com/shai-ar/open-research/actions/runs/50285779292/job/155103437445) both succeeded. Actual logs showed the expected exit codes 17/18/19, 1/2/3 durable records after interruption, 2/1/0 new writes on recovery, and 0/0/0 replay writes. Independent GitHub directory readback confirmed nine distinct immutable records in the smoke branch. No production fault was injected; the remote canary isolates real writes and crashes from actual checkpoints.

## Comparative CPU microbenchmark

[Ray issue #68973](https://github.com/ray-project/ray/issues/68973) — strict cap after retry jitter. The benchmark executes the actual isolated module from source commit `06565464ef203818cebf05d1cba349473d38d015`, Git blob `cdfc002922765060ba40958aaebbf296364c662f`, and compares the baseline against the repository's proposed post-jitter clamp and the formula in existing [upstream PR #69035](https://github.com/ray-project/ray/pull/69035).

Environment: Linux x86_64, Intel Xeon Platinum 8573C, CPython 3.12.16; 4,000 retry calls per variant per repetition, seven repetitions, deterministic seeded jitter, three captured sleep requests per call. CPU process time excludes actual waiting; no external tasks, GPU, Ray cluster, or full application benchmark.

| Variant | Median CPU µs/call | Requested sleeps over 2s (84,000 total) | Maximum requested delay |
|---|---:|---:|---:|
| Unchanged pinned baseline | 14.308 | 28,003 | 2.399980s |
| Local post-jitter clamp | 14.097 | 0 | 2.000000s |
| Existing upstream PR formula | 13.423 | 0 | 2.000000s |

These single-host timings are descriptive, not a statistically established speedup. The robust result is elimination of cap violations. The two candidate formulas differ once the exponential term exceeds the cap: the upstream proposal may concentrate requests at the cap; the local clamp retains lower jitter values. Mean requested sleeps in this workload were 1.665922s, 1.599458s and 1.632924s, respectively. Maintainer guidance should determine desired jitter semantics.

Reproduce: `python3 experiments/ray_retry_cpu_benchmark.py` or pass `--source /path/to/verified/retry.py`. The loader checks the Git blob SHA before executing, uses no actual sleeping, and preserves per-trial raw results in [results/ray-retry-cpu-2026-12-18.json](../experiments/results/ray-retry-cpu-2026-12-18.json).

## Contribution coordination

The pinned baseline and local candidate are already independently exercised by PR #10's merged regression. On December 18, the upstream issue was open and unassigned; however upstream PR #69035 is open and changes the exact retry helper and its tests. Avoid a duplicate upstream submission. The benchmark is a tested, internal comparative proposal and review aid, not an upstream contribution accepted by maintainers. No upstream writes performed.

PRs #10, #11 and #20 are merged. PRs #12–17 and #19 currently contain contribution-register markdown only; positive repository CI does not establish their upstream fixes. At the initial audit PR #18 contained a standalone experiment and workflow; see the final individual contribution review below for its subsequent pinned-source regression. Each needs its own pinned-source regression, overlap check and review. Do not blanket-merge candidate-only PRs.

The watchdog also performs a bounded serial catch-up (up to six slots or eight minutes per invocation), observing each newly dispatched worker and independently verifying its durable evidence before continuing. It stops on active, failed, unconfirmed, or timed-out recovery. This is a fallback when a completion-triggered invocation is delayed or unavailable. The hourly schedule remains unchanged.

## Final bounded historical recovery acceptance

Independent GitHub readback confirmed **21/21** Amsterdam slots (December 11–17, 17:12, 20:12 and 21:12) and exactly seven distinct daily reports. For every receipt: status committed, checkpoint belongs to the data-branch ancestry, all four configured repositories are present and complete, report content equals the checkpoint, CI reference matches the receipt, producing workflow succeeded, and its fresh-code test step succeeded. The final [bounded watchdog run 50287216985](https://github.com/shai-ar/open-research/actions/runs/50287216985) completed successfully on attempt 3. Verified state branch head: `c2536c571ad4582e19eeb0067e2d74baeccc5eb1`.

| Date (Amsterdam) | Complete checkpoint revision | Producing runs (17:12 / 20:12 / 21:12) |
|---|---|---|
| 2026-12-11 | [88dc6f7](https://github.com/shai-ar/open-research/commit/88dc6f7322b303dab2b0ce932ba05b981dc29ff7) | [50284578820](https://github.com/shai-ar/open-research/actions/runs/50284578820) / [50285057996](https://github.com/shai-ar/open-research/actions/runs/50285057996) / [50285694162](https://github.com/shai-ar/open-research/actions/runs/50285694162) |
| 2026-12-12 | [55636bd](https://github.com/shai-ar/open-research/commit/55636bd86fb734a4e31e9bf9f0969d7ef90a2cb5) | [50285918948](https://github.com/shai-ar/open-research/actions/runs/50285918948) / [50286589329](https://github.com/shai-ar/open-research/actions/runs/50286589329) / [50287287163](https://github.com/shai-ar/open-research/actions/runs/50287287163) |
| 2026-12-13 | [ad7e600](https://github.com/shai-ar/open-research/commit/ad7e60019433d6d0a95c73f32fb4994878fc691c) | [50287411797](https://github.com/shai-ar/open-research/actions/runs/50287411797) / [50287550912](https://github.com/shai-ar/open-research/actions/runs/50287550912) / [50287704024](https://github.com/shai-ar/open-research/actions/runs/50287704024) |
| 2026-12-14 | [8e38a6c](https://github.com/shai-ar/open-research/commit/8e38a6c675161b404eac7941c32ff603e1c2236b) | [50287851526](https://github.com/shai-ar/open-research/actions/runs/50287851526) / [50288008320](https://github.com/shai-ar/open-research/actions/runs/50288008320) / [50288214904](https://github.com/shai-ar/open-research/actions/runs/50288214904) |
| 2026-12-15 | [4fa7b6a](https://github.com/shai-ar/open-research/commit/4fa7b6abc2cc9357845bebce6ed8298a453fde95) | [50288416550](https://github.com/shai-ar/open-research/actions/runs/50288416550) / [50288598628](https://github.com/shai-ar/open-research/actions/runs/50288598628) / [50288820279](https://github.com/shai-ar/open-research/actions/runs/50288820279) |
| 2026-12-16 | [15b26b4](https://github.com/shai-ar/open-research/commit/15b26b4089449f85dec91d5c128e47e6b56d9da1) | [50288995674](https://github.com/shai-ar/open-research/actions/runs/50288995674) / [50289174263](https://github.com/shai-ar/open-research/actions/runs/50289174263) / [50289472472](https://github.com/shai-ar/open-research/actions/runs/50289472472) |
| 2026-12-17 | [f50aa6e](https://github.com/shai-ar/open-research/commit/f50aa6ed17c16bb9f9e1820e0a5d7e381639f6bb) | [50289729942](https://github.com/shai-ar/open-research/actions/runs/50289729942) / [50289994895](https://github.com/shai-ar/open-research/actions/runs/50289994895) / [50290198608](https://github.com/shai-ar/open-research/actions/runs/50290198608) |

This completes the bounded December 11–17 historical recovery window; it does not assert that older slots outside that window or future slots already ran, or that issue snapshots reflect the original scheduled times. Production scheduling and protected default-branch rules remain intact. The canary tests the actual remote persistence path with isolated synthetic inputs; no production checkpoint was intentionally faulted.

## Individual contribution review

PRs #10, #11 and #20 already merged. PR #18 advanced from a model to a pinned-source reader-boundary regression (commit `f0691bf215f75ad92be3b95b2cc3926e08fbd7ea`); its three hosted workflows passed, but the upstream issue has an active volunteer, so no competing submission. PR #14 corresponds to Ray #68936, fixed upstream by [PR #69032](https://github.com/ray-project/ray/pull/69032). PRs #12, #13, #15, #16, #17 and #19 have recorded upstream overlap or coordination gates in their individual PR discussions and are intentionally not merged as untested corrections. No upstream writes performed; full runtime tests and human maintainer coordination are still needed where appropriate.

