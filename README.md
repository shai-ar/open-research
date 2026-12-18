# Open Research

An independent initiative by shai-ar to advance AI engineering, security, reliability, performance and reproducibility through meaningful open-source collaboration.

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

### Contribution register (December 18, 2026)

[Recovery PR #8](https://github.com/shai-ar/open-research/pull/8) and subsequent recovery integration have merged; see the verified milestone below. The withdrawn [PR #9](https://github.com/shai-ar/open-research/pull/9) remains historical. Each of the ten contribution topics now has executable pinned-source boundary evidence, not necessarily a full upstream runtime regression.

| PR | Topic | Evidence status |
|---|---|---|
| [10](https://github.com/shai-ar/open-research/pull/10) | Retry cap | Merged; pinned regression and comparative benchmark; [CI](https://github.com/shai-ar/open-research/actions/runs/49045227073) |
| [11](https://github.com/shai-ar/open-research/pull/11) / [30](https://github.com/shai-ar/open-research/pull/30) | Mooncake fixture binding | Original merged notes-only; follow-up #30 draft, four subcases; [CI](https://github.com/shai-ar/open-research/actions/runs/50336121754) |
| [12](https://github.com/shai-ar/open-research/pull/12) | Shard integrity | Draft, four tests; [CI](https://github.com/shai-ar/open-research/actions/runs/50333573751) |
| [13](https://github.com/shai-ar/open-research/pull/13) | Producer failure | Draft, four tests; [CI](https://github.com/shai-ar/open-research/actions/runs/50334120118) |
| [14](https://github.com/shai-ar/open-research/pull/14) | Checkpoint provenance | Ready for internal review; upstream fix merged, six tests; [CI](https://github.com/shai-ar/open-research/actions/runs/50333024580) |
| [15](https://github.com/shai-ar/open-research/pull/15) | KL restore | Draft, three groups covering PPO and APPO; [CI](https://github.com/shai-ar/open-research/actions/runs/50334881905) |
| [16](https://github.com/shai-ar/open-research/pull/16) | RPC recovery | Draft, four tests; [CI](https://github.com/shai-ar/open-research/actions/runs/50334874859) |
| [17](https://github.com/shai-ar/open-research/pull/17) | Streaming JSON | Draft, four tests; [CI](https://github.com/shai-ar/open-research/actions/runs/50333816876) |
| [18](https://github.com/shai-ar/open-research/pull/18) | Ingestion validation | Draft; pinned reader boundary tests; [CI](https://github.com/shai-ar/open-research/actions/runs/50286817657) |
| [19](https://github.com/shai-ar/open-research/pull/19) | Schema consistency | Draft; three groups covering both coordinators; [CI](https://github.com/shai-ar/open-research/actions/runs/50334870290) |

Actual revisions, test commands, exact-head CI and limitations: [contribution validation dossier](docs/contribution-validation-2026-12-18.md). Remaining full-runtime gates: [issue #31](https://github.com/shai-ar/open-research/issues/31). No competing upstream submissions. Each project retains its own source, tests, license and release gates.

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
