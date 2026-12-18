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

PRs #10, #11 and #20 are merged. PRs #12–17 and #19 currently contain contribution-register markdown only; positive repository CI does not establish their upstream fixes. PR #18 contains a standalone experiment and workflow, not an integrated upstream change. Each needs its own pinned-source regression, overlap check and review. Do not blanket-merge candidate-only PRs.

The watchdog also performs a bounded serial catch-up (up to six slots or eight minutes per invocation), observing each newly dispatched worker and independently verifying its durable evidence before continuing. It stops on active, failed, unconfirmed, or timed-out recovery. This is a fallback when a completion-triggered invocation is delayed or unavailable. The hourly schedule remains unchanged.
