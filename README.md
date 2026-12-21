# Open Research

An independent initiative by shai-ar to advance AI engineering, security, reliability, performance and reproducibility through meaningful open-source collaboration.

## Current delivery evidence (2026-12-21)

The [rolling contribution ledger](docs/contribution-delivery.md) and [timestamped records](docs/contribution-delivery.jsonl) distinguish merged engineering scopes, validated drafts and open runtime gates. Run `python3 tools/contribution_ledger.py` from the repository root for the current 24-hour count rather than relying on a historical snapshot.

Latest verified work includes merged Mooncake reconciliation (#30), rolling delivery ledger tooling (#36), watchdog terminal states (#37), and the evidence-gated tool-integrity benchmark (#40). The repository rights notice (#41), refreshed rolling evidence ledger (#42), exact-head engineering backlog reconciler (#43), and agent-reliability research radar (#44) are merged. PR #12's strict indexed-shard preflight and pinned vLLM 0.35.0 CPU release validation passed regression, safetensors/Torch runtime, and native CPU inference on synchronized head `418883b651720483a0ff597597e6524889ccd3b3`; it remains draft pending upstream review and accelerated-backend validation. PR #17's xLAM parser and native release CPU server passed structural, tokenizer/DTO, localhost HTTP/SSE, and native CPU checks on synchronized head `6bf991ac6b0f42281921569010a417669abd5d36`; maintainer coordination remains. PR #38's paginated schema guard passed exact-head in-memory runtime checks on synchronized head `173863aff687ee93582706fd4826972679253206`; native SDK validation and maintainer coordination remain. See [issue #31](https://github.com/shai-ar/open-research/issues/31) for acceptance details and current handoffs.

[PR #44](https://github.com/shai-ar/open-research/pull/44) is merged; its research radar separates author-reported findings from local reproduction and its proposed fault-injection experiment remains unrun. [PR #43](https://github.com/shai-ar/open-research/pull/43) is merged; post-merge completion-hook run [50763754606](https://github.com/shai-ar/open-research/actions/runs/50763754606) reconciled exact heads and requested no retry. The reconciler does not merge PRs or deploy.

[PR #13](https://github.com/shai-ar/open-research/pull/13) is synchronized with current main at `e100afcfde493971062f8ee40f1eb5749ee4ff96`. Exact-head [Ray boundary run 50764639034](https://github.com/shai-ar/open-research/actions/runs/50764639034), [Workspace run 50764639047](https://github.com/shai-ar/open-research/actions/runs/50764639047), and [Research run 50764639063](https://github.com/shai-ar/open-research/actions/runs/50764639063) passed. The pinned Ray 2.61.0 lane passed 13 selected upstream tests (21 deselected), the unavailable-input negative control (`RayTaskError(FileNotFoundError)`, zero replay attempts), and a post-materialization Core control. That control removed the node holding two 1,049,595-byte Plasma blocks only after `.materialize()` completed; `take_all()` then raised `ObjectReconstructionFailedError` with zero Data lineage-failure notifications. It explicitly does **not** demonstrate Data-managed physical worker-loss recovery. The separate Core two-node worker-loss test passed. PR #13 remains draft until loss is induced while the Data executor is active and resource/backpressure accounting is measured.


[PR #48](https://github.com/shai-ar/open-research/pull/48) now proposes **evidence-version integrity for speech-driven tool arguments**. Its generic digest-bound authorization baseline is established prior art; the candidate research scope is narrower: bind every simulated action field to a versioned transcript source span, speaker label, language, timing and extractor-supplied normalized value, then revalidate that evidence at confirmation and commit. The prior-art review explicitly covers durable authorization, semantic replay, agent transactions, exactly-once tool effects, recorded voice-agent evaluation and transcript-finality gates. The 24-test local suite and exact code/test head `5098b5070c725a4fa49ff5944d8d858d2fa5adc2` passed full repository unittest discovery, execution-hook tests and workspace synchronization ([Research CI 50778746885](https://github.com/shai-ar/open-research/actions/runs/50778746885), [Workspace CI 50778746787](https://github.com/shai-ar/open-research/actions/runs/50778746787)). The simulator uses synthetic transcript events only: it does not evaluate ASR accuracy or prove extraction semantics, durable crash recovery, concurrency, production deployment or external side effects. Final exact-head repository CI and workspace synchronization results are linked from PR #48; the PR is open for human review and is not merged.

## Workflow

Discover → verify → reproduce → investigate → test → propose upstream → document outcomes.

Prioritize maintainer needs, reproducible evidence and sustained collaboration over contribution counts.

## Organization

- `radar/YYYY-MM-DD.md`: dated research briefs and source links.
- `investigations/`: hypotheses, reproduction steps and technical findings.
- `experiments/`: reproducible experiments and benchmarks.
- `contributions/`: upstream issue and PR links, status and lessons learned.
- `reviews/`: weekly progress and priorities.

Directories are created as material becomes available.

## Research standards

Verify issue status and existing work; respect upstream contribution and AI policies. Separate hypotheses from validated findings. Record environment, versions, commands and measured results. Never publish secrets, private data or uncoordinated vulnerability details. Review proposed upstream changes before submission. No fabricated results or automated contribution spam.

## Scope

AI/ML systems, inference optimization, agentic AI and MCP, security, distributed reliability, edge cases, regression testing and research reproducibility.

## Focused language research

- [Rattle enterprise application analysis](docs/research/rattle-enterprise-applications.md): 45 candidate high-assurance components, proof boundaries, enterprise integration limits and a reproducible evaluation protocol. This is opportunity research only; Rattle remains an unaudited research preview and is not recommended for production use.

## Engineering status (2026-12-11)

- [PR #1](https://github.com/shai-ar/open-research/pull/1): initial resumable discovery engine and CI workflow, merged.
- [PR #3](https://github.com/shai-ar/open-research/pull/3): cross-date API cooldown, merged.
- [PR #4](https://github.com/shai-ar/open-research/pull/4): per-stage remote checkpoint publication and fail-closed readback reconciliation, merged at `37c66ae` after [CI run #10](https://github.com/shai-ar/open-research/actions/runs/48785815562) passed. Live recovery remains unverified.

## Architecture and usage

`research_engine.py` discovers candidate issues from MCP Python SDK, vLLM, Ray and PyTorch. JSON checkpoints in `state/` record completed repositories and cooldowns. Candidates are not verified contribution opportunities. GitHub Actions runs tests and discovery; PR #4 adds synchronous checkpoint publication before further discovery.

Use Python 3.11+ with standard library dependencies. Run tests: `python3 -m unittest discover -s tests -v`. For live discovery, supply an authorized `GITHUB_TOKEN` through the environment and run `python3 research_engine.py` from the repository root. Never commit credentials.

## Proposed scheduling correction (PR #7)

The review branch schedules discovery at 17:12, 20:12 and 21:12 Europe/Amsterdam using timezone-aware cron. Delayed scheduled runs are not rejected by a wall-clock guard. Manual dispatch and job permissions are unchanged. This is a draft change. Baseline CI [run #13](https://github.com/shai-ar/open-research/actions/runs/48909338868) passed before the scheduling regression tests were added. `tests/test_scheduling_contract.py` checks the workflow contract, seasonal UTC offsets, absence of runtime hour rejection, manual dispatch, test dependency and permission/concurrency boundaries. Run `python3 -m unittest discover -s tests -v`. [CI run #22](https://github.com/shai-ar/open-research/actions/runs/48960989753) passed the unittest discovery step at `3169e07`; the production discovery job was correctly skipped on the PR. Maintainer review, CI on this documentation update, and live scheduler verification remain pending. The scheduler owns timing; the engine owns durable recovery. The contract tests do not simulate GitHub's scheduler or prove live delivery.

## Remaining acceptance gates

- [ ] Demonstrate live fresh-runner recovery (checkpoint implementation already merged).
- [ ] Durable idempotent report outbox and conflict reconciliation.
- [ ] Verify assignments, overlapping PRs and upstream contribution policies.
- [ ] Scheduling delay tolerance and least-privilege review.
- [ ] Isolated pinned CPU reproduction and recorded evidence.
- [ ] Maintain issue tracking, recovery ledger and research reports; reconcile project boards when access permits.

Recovery tracking: [issue #5](https://github.com/shai-ar/open-research/issues/5). Scheduling review and report outbox recovery are tracked separately.


### Evidence-gated execution (proposed)

`execution_hooks.py` provides initial receipt classification and overdue-slot detection. `python -m unittest discover` exercises missing receipts, unverified commits, CI verification and deferred outcomes. These are library primitives, not yet wired to the hosted scheduler or an independent watchdog. Remote verifiers, durable receipts, recovery dispatch and live fault injection remain required under [issue #5](https://github.com/shai-ar/open-research/issues/5). The primary mission remains upstream open-source research and contribution preparation.

#### Reliability architecture and CI gate

CI run [14](https://github.com/shai-ar/open-research/actions/runs/48938627794) passed before the root-level hook tests were explicitly included; it is not evidence that those tests passed. CI now runs `python3 -m unittest -v test_execution_hooks` in addition to the existing suite. Malformed receipts no longer suppress missing-slot detection. Fresh CI is required. Repository-owned execution, independent verification, durable receipts and an outbox remain integration gates; hosted scheduler internals are not controlled by this repository.

Production discovery now exits nonzero when its durable checkpoint is incomplete, so an interrupted or deferred discovery cannot masquerade as a successful workflow. A later invocation must resume from the checkpoint. CI [18](https://github.com/shai-ar/open-research/actions/runs/48960743124) passed on the preceding revision; fresh CI is required for this change.
## Engineering portfolio and project alignment (2026-12-13)

[Engineering portfolio](https://github.com/shai-ar/engineering-portfolio) is the broader engineering knowledge base. Open Research is the upstream contribution and reproducibility workstream, not a replacement for the portfolio. Related projects: [engineering intelligence lab](https://github.com/shai-ar/engineering-intelligence-lab), [engineering research lab](https://github.com/shai-ar/ai-engineering-research-lab), [application security](https://github.com/shai-ar/appsec-engineering-lab), [DevSecOps](https://github.com/shai-ar/devsecops-platform), [API security](https://github.com/shai-ar/api-security-engineering), [LLM security](https://github.com/shai-ar/llm-security-platform), [vulnerability management](https://github.com/shai-ar/vulnerability-management), [secure travel architecture](https://github.com/shai-ar/secure-travel-architecture). Links identify related work, not verified integration or production deployment.

### Contribution register (December 19, 2026)

All ten historical contribution topics have executable pinned-source evidence. This register distinguishes merged internal research artifacts from unmerged upstream changes and from genuine end-to-end deployment.

| PR | Topic | Current evidence |
|---|---|---|
| [10](https://github.com/shai-ar/open-research/pull/10) | Retry cap | Merged; pinned CPU regression and comparative benchmark. |
| [11](https://github.com/shai-ar/open-research/pull/11) / [30](https://github.com/shai-ar/open-research/pull/30) | Mooncake fixture binding | Notes merged; follow-up draft. Real pytest 5 baseline expected failures / 5 candidate passes; full transfer suite pending. [CI](https://github.com/shai-ar/open-research/actions/runs/50522719808) |
| [12](https://github.com/shai-ar/open-research/pull/12) | Shard integrity | Draft. 19 strict index/binary boundary cases and pinned vLLM 0.35.0 CPU loader/inference passed; upstream candidate still omits an assigned tensor when absent, and accelerated backends/upstream coordination remain. [CI](https://github.com/shai-ar/open-research/actions/runs/50680842112) |
| [13](https://github.com/shai-ar/open-research/pull/13) | Producer failure and lineage | Draft. 13 upstream Ray 2.61.0 Data replay tests, unavailable-read negative control (FileNotFoundError, zero reconstruction attempts), 18 lineage unit tests and separate Core 2 MiB node-loss probe passed. Physical Data worker loss and resource accounting remain open. [CI](https://github.com/shai-ar/open-research/actions/runs/50707271729) |
| [14](https://github.com/shai-ar/open-research/pull/14) | Checkpoint provenance | Merged comparative filesystem/source artifact for already-merged upstream fix; six tests. Distributed shard/same-step limitations retained. [CI](https://github.com/shai-ar/open-research/actions/runs/50333024580) |
| [15](https://github.com/shai-ar/open-research/pull/15) | KL restore | Merged internal artifact; actual PPO/APPO local Torch learner checkpoint-to-disk restore. [CI](https://github.com/shai-ar/open-research/actions/runs/50523829134) |
| [16](https://github.com/shai-ar/open-research/pull/16) | RPC recovery | Merged internal artifact; real spawned rank processes, bounded pipe IPC, late replies. Native vLLM queue/GPU runtime pending. [CI](https://github.com/shai-ar/open-research/actions/runs/50523828199) |
| [17](https://github.com/shai-ar/open-research/pull/17) | Streaming JSON | Draft; structural argument parser, pinned Salesforce tokenizer, localhost HTTP/SSE and installed vLLM 0.35.0 CPU native serving/generation checks passed. Exact upstream wheel artifact, full grammar/model coverage and maintainer coordination remain. [CI](https://github.com/shai-ar/open-research/actions/runs/50631547703) |
| [18](https://github.com/shai-ar/open-research/pull/18) / [33](https://github.com/shai-ar/open-research/pull/33) | Ingestion validation | Merged internal artifact; six actual CPU V1/V2 CSV and JSON configurations, exact wheel/source/locked dependencies. [CI](https://github.com/shai-ar/open-research/actions/runs/50523502881) |
| [19](https://github.com/shai-ar/open-research/pull/19) | Schema consistency | Merged internal reproduction; actual pull/push actor epochs and Arrow writer failure. Upstream lifecycle correction not implemented. [CI](https://github.com/shai-ar/open-research/actions/runs/50523829858) |

See [December 19 runtime and recovery evidence](docs/runtime-recovery-2026-12-19.md) and the [December 18 historical dossier](docs/contribution-validation-2026-12-18.md). Remaining full-runtime and maintainer gates: [issue #31](https://github.com/shai-ar/open-research/issues/31). No competing upstream submissions; each project retains its own source, tests, license and release gates.

[Workspace synchronization PR #20](https://github.com/shai-ar/open-research/pull/20) is merged. The current lockfile synchronizes nine immutable project revisions; fresh hosted clones and an idempotent second pass were independently verified through [workspace integration](https://github.com/shai-ar/open-research/actions/runs/50334870290). This is checkout compatibility, not a cross-project application build or deployment.

## Durable recovery integration (December 14, 2026)

[PR #24](https://github.com/shai-ar/open-research/pull/24) proposes transactional SQLite receipts and report outbox records, immutable GitHub-backed publication with readback reconciliation, and evidence-gated recovery requests. The production workflow configuration and scheduled slot mapping are included in the review branch. Recovery requests are persisted before dispatch; replay requires a consumer that deduplicates across process restarts. A dispatch request is not evidence of completed research.

Reproduce the unit suite with `python3 -m unittest discover -s tests -v` and `python3 -m unittest -v test_execution_hooks`. See [delivery acceptance gates](docs/recovery-delivery.md). Independent consumer integration, remote checkpoint verification and live fresh-runner fault injection remain open. No production recovery guarantee is asserted.


## Verified recovery delivery (December 18, 2026)

The earlier proposed-state descriptions above are historical. [PR #24](https://github.com/shai-ar/open-research/pull/24) is merged. An observed GH013 protected-main checkpoint write rejection was corrected without weakening rules: reviewed code remains on main, durable discovery state and immutable recovery records live on [research-state](https://github.com/shai-ar/open-research/tree/research-state/state). The independent watchdog dispatched overdue production slots, matched the committed checkpoint/report/CI reference, and skipped a verified slot on a second invocation. A fresh hosted replay left the data-branch head unchanged.

[PR #26](https://github.com/shai-ar/open-research/pull/26) is merged. The [live remote fault canary](https://github.com/shai-ar/open-research/actions/runs/50285779292) passed all three hard-exit phases and a separate fresh-runner recovery job with zero replay writes. It uses isolated synthetic records on research-recovery-smoke, not production faults. The [evidence dossier](docs/milestone-evidence-2026-12-18.md) includes actual run IDs, verified revisions, comparative CPU microbenchmark results and contribution overlap review.

- [x] Durable receipts, independently verified checkpoint and report publication.
- [x] Independent production watchdog dispatch and fresh hosted replay.
- [x] Isolated hosted remote fault-injection and recovery tests.
- [x] Pinned-source comparative retry-helper CPU microbenchmark and raw evidence.
- [x] Reconcile the complete bounded December 11–17 window: 21 independently verified receipts and seven daily reports. Reconstructed reports reflect actual retrieval time, not historical snapshots.
- [x] Execute pinned-source boundary experiments for all ten contribution topics; see the current register and dossier.
- [ ] Complete upstream full-runtime testing and human review/coordination where applicable. No duplicate upstream submissions.

The detailed [runbook](docs/recovery-delivery.md) documents the remaining limitations and manual recovery inputs.

The watchdog also performs a bounded serial catch-up (up to six slots or eight minutes per invocation), observing each newly dispatched worker and independently verifying its durable evidence before continuing. It stops on active, failed, unconfirmed, or timed-out recovery. This is a fallback when a completion-triggered invocation is delayed or unavailable. The hourly schedule remains unchanged.


## Production confirmation fix (December 19, 2026)

[PR #34](https://github.com/shai-ar/open-research/pull/34) fixed immediate-absent readback after immutable publication. CI confirmed the bounded read-only retry, and post-merge [live canary](https://github.com/shai-ar/open-research/actions/runs/50522317686) verified one actual isolated write and zero duplicate writes despite two injected absent reads. The [watchdog](https://github.com/shai-ar/open-research/actions/runs/50522317706) independently recovered the December 19 17:12 Amsterdam slot; exact checkpoint and canonical report were verified on `research-state`. No schedules or token permissions changed. See the [runtime and recovery evidence](docs/runtime-recovery-2026-12-19.md) for precise limitations.

[Rights and disclaimer](NOTICE.md) · [Security policy](SECURITY.md)