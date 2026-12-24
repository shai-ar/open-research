# Open Research

An independent initiative by shai-ar to advance AI engineering, security, reliability, performance and reproducibility through meaningful open-source collaboration.

## Current delivery evidence (2026-12-24)

The [engineering evidence ledger](docs/contribution-delivery.md) and timestamped records preserve reproducible delivery evidence, immutable revisions, CI references and open runtime gates. They are an audit and reproducibility aid, not a public quota or contribution target.

The latest branch-maintained 24-hour snapshot at 2026-12-24 15:10:50 UTC records **13 scopes (2 merged, 11 draft/review-ready; shortfall 50 against the aspirational 63 target)**. This is a working-branch evidence view, not a merged-main or profile-graph count; PR #72 remains open. Run `python3 tools/contribution_ledger.py` to recompute from the ledger.

Merged internal deliverables include indexed checkpoint preflight (#12), xLAM parser and bounded completed-array fallback (#17), MCP pagination validation (#38), Mooncake fixture reconciliation (#30), rolling ledger tooling (#36), watchdog terminal states (#37), evidence-gated tool-integrity benchmark (#40), repository rights notice (#41), backlog reconciliation (#43), agent-reliability radar (#44), source-grounded research radar (#46), speech-evidence integrity prototype (#48), global AI research landscape (#49), Prometheus cardinality analyzer (#52), Rattle application research (#56), deterministic ledger reference kernel (#57), README evidence reconciliation (#53/#58), bounded Ray metrics workload harness (#54), revision-aware ledger semantics (#59), matched Ray metrics comparison (#60), Ray metrics lifecycle controls (#64), Ray generator terminal-error contract (#65), seeded semantic-oracle replay controls (#71), parser-depth boundary contract (#73), ASGI parse-error request-ID recovery (#74), task-bound authorization predicate (#75), deterministic agent trajectory signals (#76), Ray lineage error-classification research (#79), and Ray metadata error identity coverage (#80). These are repository artifacts; upstream deployment is claimed only where explicitly documented. PRs #71, #73, #74, #75, #76 and #79 were merged by the repository owner with exact-head CI passing, but GitHub records no formal review submissions for those six; do not describe them as independently reviewed.

Open review-ready work includes [PR #67](https://github.com/shai-ar/open-research/pull/67) for pinned stateless MCP SDK interoperability and two-process proxy routing; [#68](https://github.com/shai-ar/open-research/pull/68) for principal-bound handles and SQLite isolation; [#78](https://github.com/shai-ar/open-research/pull/78) for the Ray 2.61.0 NumPy safe-deserialization contract; [#82](https://github.com/shai-ar/open-research/pull/82) for an exact-head CPU compatibility check of the current upstream Ray producer-error candidate; [#83](https://github.com/shai-ar/open-research/pull/83) for MCP Python SDK v2.4.1 page-two schema compatibility; [#84](https://github.com/shai-ar/open-research/pull/84) for the v2.4.1 elicitation list-boundary comparison across legacy and modern protocol paths; [#86](https://github.com/shai-ar/open-research/pull/86) for the bounded multi-round-trip retry termination contract; and [#87](https://github.com/shai-ar/open-research/pull/87) for deterministic state-only retry pacing and reset behavior. PR #82 is a revision of the merged #80 identity scope, not a separate delivery scope. Exact-head Research and Workspace checks passed for these current heads; #78 also passed its dedicated Ray boundary workflow; #83 passed its MCP runtime, Research and Workspace workflows; #84 passed its pinned-release runtime, Research and Workspace workflows; #86 passed its pinned retry-bound runtime, Research and Workspace workflows; #87 passed pinned state-only backoff runtime [51507779646](https://github.com/shai-ar/open-research/actions/runs/51507779646), Research [51507779631](https://github.com/shai-ar/open-research/actions/runs/51507779631), and Workspace [51507779649](https://github.com/shai-ar/open-research/actions/runs/51507779649). PR #81 remains draft for deterministic Ray Data joint-failure routing; physical Data-managed replay is still unresolved. These bounded internal artifacts require independent human review. Draft [PR #89](https://github.com/shai-ar/open-research/pull/89) adds a deterministic fault-persistence and lost-ack retry-safety matrix; seven tests and exact-code-head Research, Workspace and dedicated CPU checks passed. The in-memory model is not a wire-level or durable exactly-once result. The cited MCP-Injector study is now accepted at NeurIPS 2026 (poster), per the University of Luxembourg ORBilu record and official NeurIPS index. Draft [PR #90](https://github.com/shai-ar/open-research/pull/90) adds a native MCP page-two schema-refresh candidate against the pinned v2.4.1 release; its baseline and six candidate tests plus exact-head Research/Workspace checks passed. The patch is applied only in an ephemeral checkout; upstream issue #4132 remains unassigned, so no upstream submission was made.

[PR #80](https://github.com/shai-ar/open-research/pull/80) is merged. Its exact-head [Ray metadata error identity matrix](https://github.com/shai-ar/open-research/actions/runs/51419489847), [Research](https://github.com/shai-ar/open-research/actions/runs/51419489831) and [Workspace](https://github.com/shai-ar/open-research/actions/runs/51419489841) checks passed. It verifies task-bound terminal-error identity across inline, threaded and synchronous size-fallback metadata fetchers; it does not demonstrate physical worker loss or full Data lineage replay.

[PR #70](https://github.com/shai-ar/open-research/pull/70) documents the stateless MCP reliability evidence. [PR #13](https://github.com/shai-ar/open-research/pull/13) remains draft: the physical Data worker-loss probe did not observe producer replay and its consumer timed out. [PR #81](https://github.com/shai-ar/open-research/pull/81) now reproduces the joint terminal-generator-error/pending-block-loss routing gap through the real executor dispatcher, but uses a deterministic fake Core stream and a spied reconstruction handler; it does not execute replay. [PR #82](https://github.com/shai-ar/open-research/pull/82) verifies the current upstream #68903 candidate's producer-error handling across three metadata-fetcher modes, without claiming physical loss or Data-managed replay. PR #13's branch still needs synchronization with current main before any further review. No upstream Ray repository was modified.
Current native/runtime validation and remaining gates:

- [PR #12](https://github.com/shai-ar/open-research/pull/12) merged on 2026-12-21 (merge `14936a522d81a12c80701a38108870cb17f5e406`). Its pinned vLLM 0.35.0 CPU release lane verified strict indexed-shard preflight, real safetensors/Torch tensor loading and unconstrained inference. Accelerated-backend parity and upstream coordination with vLLM #73786 / PR #54230 remain; this is a merged internal comparative artifact, not an upstream loader fix.
- [PR #17](https://github.com/shai-ar/open-research/pull/17) merged on 2026-12-21 (merge `bff8555b8fd9c3b6b82e031719030d78172f363d`). Its pinned native CPU release and localhost HTTP/SSE compatibility checks passed. The bounded completed-array fallback is not native incremental streaming; upstream parser acceptance and maintainer coordination remain separate gates.
- [PR #38](https://github.com/shai-ar/open-research/pull/38) merged on 2026-12-21 (merge `15695730f899a953d2a277001e1a78a8bd417151` is the MCP PR's recorded merge commit). Its five pinned in-memory client/server groups and exact-head repository/workspace checks passed. The result is a stable serial-session caller guard, not a native SDK or remote/stateless transport fix; upstream #4132 coordination remains.
- [PR #13](https://github.com/shai-ar/open-research/pull/13), current head `973c9c9306ae6a43fcbae260491b7145c0402407`, remains open/draft. Pinned Ray 2.61.0 lineage tests passed and the physical plan was `ReadRange -> MapBatches(produce) -> MapBatches(consume)` with fusion disabled. The driver/head/victim nodes were distinct and the producer-output gate was reached. The final bounded physical-loss run [50923741588](https://github.com/shai-ar/open-research/actions/runs/50923741588) still failed Data-managed replay: no lineage failure notification was observed and the consumer timed out. The source-level contract merged in [PR #65](https://github.com/shai-ar/open-research/pull/65) now explains the routing mismatch at Ray 2.61.0 commit `57eb4449db0fd947ffd304817e4e063bcf7adeb3`: after a block ref is yielded, a terminal generator task error can be returned as the generator completion ref; `DataOpTask` consumes that non-nil ref as metadata, so a generic task error bypasses the executor's `ObjectLostError`-only lineage replay entry. The deterministic contract and `StopIteration -> ObjectLostError` control passed, but this is not a physical replay success or an upstream fix. No exactly-once/resource-accounting result is claimed. Keep PR #13 draft; do not repeat physical-loss injection until a reviewed upstream-side fix is validated against real Data-managed recovery.
- [PR #46](https://github.com/shai-ar/open-research/pull/46) merged at head `aa4658f600d5076de6ba700c08bffcf40e97b3c1`: source-grounded Ray replay, vLLM shard and version-aware MCP radar passed exact-head [Research 50908350411](https://github.com/shai-ar/open-research/actions/runs/50908350411) and [Workspace 50908350397](https://github.com/shai-ar/open-research/actions/runs/50908350397). Proposed runtime experiments remain unrun and are tracked separately.
- [PR #54](https://github.com/shai-ar/open-research/pull/54) merged at head `100770ec53245b8ffe53280ada73a4d10c430b7e`: the single-node workload harness bounds each Prometheus scrape, including the idle snapshot, to 16 MiB by default and rejects oversize before persistence. Seven regression tests and exact-head Research [50921852349](https://github.com/shai-ar/open-research/actions/runs/50921852349) / Workspace [50921852265](https://github.com/shai-ar/open-research/actions/runs/50921852265) passed. 
- [PR #60](https://github.com/shai-ar/open-research/pull/60) merged: matched Ray 2.53.0/2.61.0 single-node CPU metrics comparison with raw Prometheus artifacts, SHA-256 manifests, and two documented observation runs. Exact-head Research [50925888415](https://github.com/shai-ar/open-research/actions/runs/50925888415), Workspace [50925888390](https://github.com/shai-ar/open-research/actions/runs/50925888390), and comparison [50925888403](https://github.com/shai-ar/open-research/actions/runs/50925888403) passed. Results are descriptive, not a statistical or production performance claim.
- [PR #64](https://github.com/shai-ar/open-research/pull/64) merged at `ee7bfcca7ab69585f2c90d23e7fa5b5d69277be6`: added a separate fresh-cluster one-job control and an unauthenticated metrics scrape rejection check for token-enabled Ray releases. The comparator validates nested control manifests and hashes and reports a separate matched control. Exact-head Research [50930406726](https://github.com/shai-ar/open-research/actions/runs/50930406726), Workspace [50930406590](https://github.com/shai-ar/open-research/actions/runs/50930406590), and Ray 2.53.0/2.61.0 runtime plus comparison [50930406642](https://github.com/shai-ar/open-research/actions/runs/50930406642) passed. Bounded exported-series evidence only; no process-memory or production performance claim.
- [PR #65](https://github.com/shai-ar/open-research/pull/65) merged at `7c13b84af2ab8dd5a807e23df45895366b03872f`: pinned Ray 2.61.0 generator terminal-error routing with the real `ObjectRefGenerator._next_sync`, `DataOpTask.on_data_ready`, and inline metadata fetcher. The terminal-error case returned a generic `RuntimeError` while the block ref remained pending and did not reach lineage replay; the `StopIteration -> ObjectLostError` control reached the replay-capable exception path. Exact-head contract [50931176837](https://github.com/shai-ar/open-research/actions/runs/50931176837), Research [50931176906](https://github.com/shai-ar/open-research/actions/runs/50931176906), and Workspace [50931176918](https://github.com/shai-ar/open-research/actions/runs/50931176918) passed. This is a deterministic routing contract, not a physical worker-loss or Data replay success.

- [PR #49](https://github.com/shai-ar/open-research/pull/49) merged: source-grounded global AI/ML landscape with primary references and six reproducible research directions; no comparative benchmark is claimed.
- [PR #59](https://github.com/shai-ar/open-research/pull/59) merged: ledger revisions now preserve the earliest delivered_at and select the latest verified_at status, preventing retries from refreshing the rolling window. Exact-head Research [50923575678](https://github.com/shai-ar/open-research/actions/runs/50923575678) and Workspace [50923575732](https://github.com/shai-ar/open-research/actions/runs/50923575732) passed. Its 2026-12-21T23:33:48Z recomputation is a historical snapshot; later merged scopes (#64 and #65) are recorded in the subsequent ledger revision.
- [PR #53](https://github.com/shai-ar/open-research/pull/53) and [PR #58](https://github.com/shai-ar/open-research/pull/58) are merged as one README evidence scope; #58 corrects the Ray Data fusion/reconstruction handoff against exact runtime logs.

- [PR #56](https://github.com/shai-ar/open-research/pull/56) merged on 2026-12-21 (merge `baadf2352027df27ba691ac6ba1019f9f630723f`): 45 source-grounded Rattle enterprise application candidates, proof boundaries, limitations and evaluation protocol. These are research hypotheses, not implementations or deployments; Rattle's unaudited research-preview/no-production warning is preserved.
- [PR #57](https://github.com/shai-ar/open-research/pull/57) merged on 2026-12-21 (merge `d0bef3faee92248d8b78322746dbf18f9b13fc1d`): immutable Python ledger reference kernel, integer minor-unit conservation, idempotent replay, conflicting-ID rejection, signed bounds and eight standard-library tests. It is an executable reference model, not a Rattle implementation, formal proof, persistent or distributed ledger.
- [PR #52](https://github.com/shai-ar/open-research/pull/52) merged on 2026-12-21 (merge `256f653e9af2278fae8e4c5450d06a1645c87b3a`): dependency-free Prometheus snapshot analysis and seven deterministic parser tests passed exact-head [Research 50822498728](https://github.com/shai-ar/open-research/actions/runs/50822498728) and [Workspace 50822498807](https://github.com/shai-ar/open-research/actions/runs/50822498807). It is an analysis primitive for [issue #51](https://github.com/shai-ar/open-research/issues/51), not a Ray cluster benchmark or process-memory retention result.
- [PR #50](https://github.com/shai-ar/open-research/pull/50), ledger head `3d5f5273c2dfe654f7ae28cdbea8b160730a00b3`: rolling snapshot records the verified scope statuses as of 2026-12-21 14:29:32 UTC. Exact-head [Research 50822738238](https://github.com/shai-ar/open-research/actions/runs/50822738238) and [Workspace 50822737986](https://github.com/shai-ar/open-research/actions/runs/50822737986) passed. The ledger PR remains draft pending human review; ledger maintenance is not counted as another contribution.

[PR #43](https://github.com/shai-ar/open-research/pull/43) and [PR #44](https://github.com/shai-ar/open-research/pull/44) are merged. The backlog reconciler records exact-head terminal states without merging or deploying; the research radar distinguishes source-reported findings from local reproduction.

[PR #46](https://github.com/shai-ar/open-research/pull/46) merged at `dc55c41bb6eb87df7f6c5b255d37ec826dd424ff`, adding source-grounded Ray replay, vLLM shard and version-aware MCP research. [PR #48](https://github.com/shai-ar/open-research/pull/48) merged at `7e4b9b99d735e588a8c13e0971a63c4a4957405a`, adding a CPU-only protocol prototype that binds speech-derived tool arguments to versioned transcript source spans and revalidates evidence at commit. Its 24-test suite and exact-code/documentation CI passed; no ASR accuracy, production or external exactly-once guarantee is claimed.

See [issue #31](https://github.com/shai-ar/open-research/issues/31) for the Ray Data generator terminal-error diagnosis and reviewed next steps, and [issue #51](https://github.com/shai-ar/open-research/issues/51) for the bounded Ray metrics-cardinality experiment. The upstream Ray #59997 observations remain reporter evidence; histogram lifecycle, repeated observation cost, and per-tag bookkeeping are hypotheses requiring pinned local reproduction.


[PR #48](https://github.com/shai-ar/open-research/pull/48) now proposes **evidence-version integrity for speech-driven tool arguments**. Its generic digest-bound authorization baseline is established prior art; the candidate research scope is narrower: bind every simulated action field to a versioned transcript source span, speaker label, language, timing and extractor-supplied normalized value, then revalidate that evidence at confirmation and commit. The prior-art review explicitly covers durable authorization, semantic replay, agent transactions, exactly-once tool effects, recorded voice-agent evaluation and transcript-finality gates. The 24-test local suite and exact code/test head `5098b5070c725a4fa49ff5944d8d858d2fa5adc2` passed full repository unittest discovery, execution-hook tests and workspace synchronization ([Research CI 50778746885](https://github.com/shai-ar/open-research/actions/runs/50778746885), [Workspace CI 50778746787](https://github.com/shai-ar/open-research/actions/runs/50778746787)). The simulator uses synthetic transcript events only: it does not evaluate ASR accuracy or prove extraction semantics, durable crash recovery, concurrency, production deployment or external side effects. Final exact-head repository CI and workspace synchronization results are linked from PR #48; the PR is open for human review and is not merged.

## Workflow

Discover → verify → reproduce → investigate → test → propose upstream → document outcomes.

Prioritize maintainer needs, reproducible evidence and sustained collaboration over contribution counts.

## Organization

- `radar/YYYY-MM-DD.md`: dated research briefs and source links.
- `research/`: dated cross-lab research landscapes, reproducibility plans and technical reports; see [the 2026-12-21 global AI frontier landscape](research/2026-12-21-global-ai-frontier-landscape.md).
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

## MCP release compatibility (December 23, 2026)

[PR #83](https://github.com/shai-ar/open-research/pull/83) validates the page-two output-schema guard against the released Python SDK v2.4.1 at immutable commit `8472c8a24364fe3015cae5948de5f58904edd708`. Five real in-memory client/server tests passed on the frozen release dependency lock. Final-head MCP runtime [51461420659](https://github.com/shai-ar/open-research/actions/runs/51461420659), Research [51461420697](https://github.com/shai-ar/open-research/actions/runs/51461420697) and Workspace [51461420651](https://github.com/shai-ar/open-research/actions/runs/51461420651) passed at `234f58a3a78452c0343d4378a32f599a02e3fe4e`.

A separate current-main source read at `528341bdd3b0a60b68823050865b18243e6c49ac` found the same `session.py` blob (`dc3abf1ea28cf7adb5282edb5d9ab4f76d3c218e`): `ClientSession.validate_tool_result()` still refreshes a missing schema with cursorless `list_tools()`. The high-level client has a separate bounded cursor-aware relist helper; it does not establish that the session-level schema-refresh gap is fixed. This is source inspection, not a current-main runtime test. Upstream [python-sdk #4132](https://github.com/modelcontextprotocol/python-sdk/issues/4132) remains open. The internal guard is serial-session-only, not a native SDK fix or remote/stateless transport guarantee.


PR [#88](https://github.com/shai-ar/open-research/pull/88) adds a pinned MCP Python SDK 2.4.1 cancellation-ordering regression: cancellation during state-only backoff produces one wait and zero subsequent retry callbacks. Exact-head MCP runtime [51515680158](https://github.com/shai-ar/open-research/actions/runs/51515680158), Research [51515680033](https://github.com/shai-ar/open-research/actions/runs/51515680033), and Workspace [51515680022](https://github.com/shai-ar/open-research/actions/runs/51515680022) passed. This is pure-driver cancellation evidence only; no transport/server cancellation, rollback, durable checkpoint, global deadline or idempotent side-effect claim. PR #88 remains open for independent review.


## Protocol-level MCP reliability research (2026-12-24)

[PR #91](https://github.com/shai-ar/open-research/pull/91) reviews three complementary evaluation dimensions: protocol-level contracts (ACP, arXiv:2612.16953v1, 2026-12-10), persistence-aware tool fault injection (MCP-Injector, arXiv:2610.32555v1, 2026-10-23; subsequently listed as a NeurIPS 2026 poster), and effect-scored agent evaluation (DynamicMCPBench, EMNLP 2026 Industry Track). The review distinguishes author-reported research results from local reproduction and proposes a deterministic CPU-only experiment; no new benchmark result is claimed.

Exact PR head `d5d39602021635f099267a8a864a54be3a4ca131` passed Research [51529068783](https://github.com/shai-ar/open-research/actions/runs/51529068783) and Workspace [51529068820](https://github.com/shai-ar/open-research/actions/runs/51529068820). The Research job ran 181 repository tests (one intentional skip), six execution-hook tests and the rolling-ledger recomputation. The proposed implementation remains gated on a non-overlap review against [#71](https://github.com/shai-ar/open-research/pull/71) (semantic-oracle replay) and [#89](https://github.com/shai-ar/open-research/pull/89) (fault persistence and retry safety).

## MCP reasoning reward-proxy audit — 2026-12-24

[PR #92](https://github.com/shai-ar/open-research/pull/92) adds five deterministic CPU-only tests for the mathematical limits of the lexical-density and adjacent-embedding-cosine shaping terms described in [MCPDisCo](https://arxiv.org/abs/2610.14956). Exact head `f10b85cab2d52ef4276b2a4f67d9f831654f5ec1` passed dedicated audit [51562864815](https://github.com/shai-ar/open-research/actions/runs/51562864815), Research [51562864800](https://github.com/shai-ar/open-research/actions/runs/51562864800), and Workspace [51562864704](https://github.com/shai-ar/open-research/actions/runs/51562864704). The tests use synthetic keyword-stuffing and vector-collision fixtures; they do not reproduce the paper's encoder, training, data or benchmark results. PR #92 remains draft pending independent review.

## Latest active research increments — 2026-12-24

- [PR #94 — MCP SDK conformance evidence](https://github.com/shai-ar/open-research/pull/94): versioned evidence protocol separating official wire conformance from application-level security and effect semantics. Exact-head Research and Workspace passed; no SDK conformance run is claimed.
- [PR #95 — Evidence-bounded post-failure reporting](https://github.com/shai-ar/open-research/pull/95): deterministic standard-library validator for structured claims against frozen tool-event evidence, including ambiguous write acknowledgement and evidence-matched recovery. Twelve dedicated tests passed locally; exact-head Research and Workspace passed. No LLM or production trace result is claimed.
