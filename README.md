# Open Research

An independent initiative by shai-ar to advance AI engineering, security, reliability, performance and reproducibility through meaningful open-source collaboration.

## Current delivery evidence (2026-12-26)

The [rolling contribution ledger](docs/contribution-delivery.md) and [timestamped records](docs/contribution-delivery.jsonl) distinguish merged engineering scopes, validated drafts and open runtime gates. The latest independently reconciled 24-hour snapshot at 2026-12-26 09:22:03 UTC is **6/63 scopes (0 merged, 6 draft/review-ready; shortfall 57)**. The six in-window scopes (#102–#107) are exact-head CI-verified drafts; none is merged or an upstream acceptance. Scope #101 expired at 09:14:31 UTC and #99 expired earlier. The #106 verification revision is the same scope, not an additional contribution. Run `python3 tools/contribution_ledger.py` from the repository root for the live count.


## Verified research increments — 2026-12-26

- [PR #101](https://github.com/shai-ar/open-research/pull/101) ran the official frozen MCP `2026-07-28` server requirements against pinned SDK/runner revisions. All 37 release-scored scenarios passed; 13 task/pending scenarios were explicitly not scored, and their 25 failed assertions remain visible in the raw artifact. This is server-fixture conformance evidence, not client/OAuth or production conformance. Exact-head conformance [51761257572](https://github.com/shai-ar/open-research/actions/runs/51761257572), Research [51761257618](https://github.com/shai-ar/open-research/actions/runs/51761257618), and Workspace [51761257459](https://github.com/shai-ar/open-research/actions/runs/51761257459) passed.
- [PR #102](https://github.com/shai-ar/open-research/pull/102) adds a log-space exact finite-distribution calculator for tie-inclusive ranking risk across repeated binary evaluations. Exact-head Research [51783439618](https://github.com/shai-ar/open-research/actions/runs/51783439618) and Workspace [51783439637](https://github.com/shai-ar/open-research/actions/runs/51783439637) passed. The independent stationary Bernoulli model is illustrative, not an LLM/agent benchmark.
- [PR #103](https://github.com/shai-ar/open-research/pull/103) implements tool-call Shannon entropy and directed adjacent-plan KL divergence with explicit empty, degenerate and zero-support behavior. Exact-head Research [51790200859](https://github.com/shai-ar/open-research/actions/runs/51790200859) and Workspace [51790200861](https://github.com/shai-ar/open-research/actions/runs/51790200861) passed. This is formula-level work on structured synthetic inputs, not a GAIA/WebVoyager reproduction.
- [PR #105](https://github.com/shai-ar/open-research/pull/105) adds an exact dynamic program for repeated-look Bernoulli threshold-crossing risk, with direct-enumeration and subnormal-float regressions. Exact-head Research [51812114479](https://github.com/shai-ar/open-research/actions/runs/51812114479) and Workspace [51812114507](https://github.com/shai-ar/open-research/actions/runs/51812114507) passed. This is a known-null synthetic calculation, not an agent benchmark reproduction.
- [PR #107](https://github.com/shai-ar/open-research/pull/107) adds a source-grounded DynamicMCPBench effect-scoring radar and an executed synthetic receipt-aware comparison. Seven tests passed locally; four scorers were compared over seven ambiguous/retry outcomes, with false-success counts of 4/2/1/0 for answer-only/exact-trace/effect/effect-plus-receipt. Exact-head Research [51927512376](https://github.com/shai-ar/open-research/actions/runs/51927512376) and Workspace [51927512372](https://github.com/shai-ar/open-research/actions/runs/51927512372) passed. This is a synthetic fixture, not an LLM or live MCP benchmark; receipts are in-memory, not durable. The radar records the official vLLM v0.36.0 release (2026-12-25), current overlap with PyTorch #211191, vLLM #77937, MCP SDK #4132, Ray #68903 and Mooncake #78020, and a proposed Python/Rust frontend compatibility lane that remains unrun. The #13 Ray evidence was refreshed to the current synchronized head; its destructive Data replay job remains skipped.
- [PR #106](https://github.com/shai-ar/open-research/pull/106) exact current head `f6a5656a360fad6cd447bc8824c2e21fe458a8cf` passed Research [51901028386](https://github.com/shai-ar/open-research/actions/runs/51901028386) and Workspace [51901028400](https://github.com/shai-ar/open-research/actions/runs/51901028400). Dedicated CPU job [160464298476](https://github.com/shai-ar/open-research/actions/runs/51901028386/job/160464298476) installed pinned PyTorch 2.10.0+cpu, ran the deterministic reproduction and passed all six focused tests. Fused paths left parameter version deltas at zero and produced gradients differing from the reference; unfused controls detected mutation. CPU-only reproduction, not an upstream fix.
- [PR #104](https://github.com/shai-ar/open-research/pull/104) adds a standard-library beta-binomial sensitivity model for within-configuration correlation in repeated binary evaluations. Eight deterministic tests passed as part of 189 repository tests; exact-head Research [51797600107](https://github.com/shai-ar/open-research/actions/runs/51797600107) and Workspace [51797600127](https://github.com/shai-ar/open-research/actions/runs/51797600127) passed. This is an analytic extension of #102, not a measured agent benchmark.

Merged internal deliverables include indexed checkpoint preflight (#12), xLAM parser and bounded completed-array fallback (#17), MCP pagination validation (#38), Mooncake fixture reconciliation (#30), rolling ledger tooling (#36), watchdog terminal states (#37), the evidence-gated tool-integrity benchmark (#40), repository rights notice (#41), backlog reconciliation (#43), agent-reliability radar (#44), source-grounded research radar (#46), speech-evidence integrity prototype (#48), rolling ledger snapshot (#50), global AI research landscape (#49), Prometheus cardinality analyzer (#52), Rattle application research (#56), deterministic ledger reference kernel (#57), README evidence reconciliation (#53/#58), bounded Ray metrics workload harness (#54), revision-aware rolling-ledger semantics (#59), matched Ray 2.53.0/2.61.0 metrics comparison (#60), Ray metrics lifecycle controls (#64), and Ray generator terminal-error contract (#65). These are repository artifacts; upstream deployment is claimed only where explicitly documented.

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
- [PR #59](https://github.com/shai-ar/open-research/pull/59) merged: ledger revisions now preserve the earliest delivered_at and select the latest verified_at status, preventing retries from refreshing the rolling window. Exact-head Research [50923575678](https://github.com/shai-ar/open-research/actions/runs/50923575678) and Workspace [50923575732](https://github.com/shai-ar/open-research/actions/runs/50923575732) passed. Its 2026-12-21T23:33:48Z recomputation is a historical snapshot: 13/63 scopes, 13 merged, 0 draft/review-ready; shortfall 50. The latest 2026-12-22T00:04:18Z ledger includes two later merged scopes (#64 and #65), reaching 15/63.
- [PR #53](https://github.com/shai-ar/open-research/pull/53) and [PR #58](https://github.com/shai-ar/open-research/pull/58) are merged as one README evidence scope; #58 corrects the Ray Data fusion/reconstruction handoff against exact runtime logs.

- [PR #56](https://github.com/shai-ar/open-research/pull/56) merged on 2026-12-21 (merge `baadf2352027df27ba691ac6ba1019f9f630723f`): 45 source-grounded Rattle enterprise application candidates, proof boundaries, limitations and evaluation protocol. These are research hypotheses, not implementations or deployments; Rattle's unaudited research-preview/no-production warning is preserved.
- [PR #57](https://github.com/shai-ar/open-research/pull/57) merged on 2026-12-21 (merge `d0bef3faee92248d8b78322746dbf18f9b13fc1d`): immutable Python ledger reference kernel, integer minor-unit conservation, idempotent replay, conflicting-ID rejection, signed bounds and eight standard-library tests. It is an executable reference model, not a Rattle implementation, formal proof, persistent or distributed ledger.
- [PR #52](https://github.com/shai-ar/open-research/pull/52) merged on 2026-12-21 (merge `256f653e9af2278fae8e4c5450d06a1645c87b3a`): dependency-free Prometheus snapshot analysis and seven deterministic parser tests passed exact-head [Research 50822498728](https://github.com/shai-ar/open-research/actions/runs/50822498728) and [Workspace 50822498807](https://github.com/shai-ar/open-research/actions/runs/50822498807). It is an analysis primitive for [issue #51](https://github.com/shai-ar/open-research/issues/51), not a Ray cluster benchmark or process-memory retention result.
- [PR #50](https://github.com/shai-ar/open-research/pull/50), ledger head `3d5f5273c2dfe654f7ae28cdbea8b160730a00b3`: rolling snapshot records eight verified scopes as of 2026-12-21 14:29:32 UTC (3 merged, 5 draft/review-ready; shortfall 55). Exact-head [Research 50822738238](https://github.com/shai-ar/open-research/actions/runs/50822738238) and [Workspace 50822737986](https://github.com/shai-ar/open-research/actions/runs/50822737986) passed. The ledger PR remains draft pending human review; ledger maintenance is not counted as another contribution.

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

- [Deterministic MCP agent trajectory signals](docs/research/mcp-agent-trajectory-signals.md): PR #76 adds seven deterministic tests for observable no-progress, plan transitions and state progress. Exact-head Research/Workspace checks passed at `c23118234297b2b45c2f2f312d05b7cb744a2d0c`; the updated README requires fresh CI. The trace fixtures are synthetic and do not establish semantic correctness or production reliability.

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

## Stateless MCP reliability evidence (2026-12-22)

Two reviewable internal proposals extend the MCP work from serial-session pagination guards to stateless transport and application-level authority:

- [PR #67](https://github.com/shai-ar/open-research/pull/67) documents migration to the MCP `2026-07-28` stateless protocol and adds pinned Python SDK interoperability tests. Exact head `561e462a8e32384d5a7bcf0eba7b8ac49b0fa2ba` passed the MCP SDK interoperability workflow [51007516359](https://github.com/shai-ar/open-research/actions/runs/51007516359), Research [51007516366](https://github.com/shai-ar/open-research/actions/runs/51007516366), and Workspace [51007516351](https://github.com/shai-ar/open-research/actions/runs/51007516351). The two-process localhost proxy demonstrates independent worker routing for this fixture; it does not establish production load-balancer failover, principal authentication, durable state, lost-response recovery, or exactly-once effects.
- [PR #68](https://github.com/shai-ar/open-research/pull/68) adds principal-bound application handles with in-memory and SQLite reference stores. Exact head `16d7587d971ab452644afa23409765578a1b61c3` passed handle contract [51121019664](https://github.com/shai-ar/open-research/actions/runs/51121019664), Research [51121019729](https://github.com/shai-ar/open-research/actions/runs/51121019729), and Workspace [51121019755](https://github.com/shai-ar/open-research/actions/runs/51121019755). These tests cover scoped access, revocation, expiry, persistence across store instances and concurrent SQLite writes; they do not prove distributed consensus, cross-region consistency, or exactly-once execution.

Both PRs are open for independent human review. Green exact-head CI is not a merge or production-deployment claim.

A useful next experiment is to separate four properties that are often conflated: stateless transport, explicit application-state handles, deterministic semantic verification, and idempotent side-effect commit. Narayan, Wajid and Agrawala's [arXiv:2612.16953v1](https://arxiv.org/abs/2612.16953), submitted 2026-12-10, reports that its MCP + deterministic execution-oracle + retry baseline also reaches zero false commitments (TCR 0.855), while full ACP reports TCR 0.900; schema-only verification does not. This author-reported preprint has not been independently reproduced here. Its ablation motivates a controlled comparison of oracle-gated stateless requests, typed recovery feedback, explicit handles and response-loss replay. The experiment should measure false commits, correct completion, duplicate effects, retries, token/call cost and p50/p95 latency with identical deterministic fixtures and seeds.
