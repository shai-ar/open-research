# Open Research

An independent initiative by shai-ar to advance AI engineering, security, reliability, performance and reproducibility through meaningful open-source collaboration.

## Current delivery evidence (2026-12-21)

The [rolling contribution ledger](docs/contribution-delivery.md) and [timestamped records](docs/contribution-delivery.jsonl) distinguish merged engineering scopes, validated drafts and open runtime gates. Run `python3 tools/contribution_ledger.py` from the repository root for the current 24-hour count rather than relying on a historical snapshot.

Latest verified work includes merged Mooncake reconciliation (#30), rolling delivery ledger tooling (#36), watchdog terminal states (#37), and the evidence-gated tool-integrity benchmark (#40). The repository rights notice (#41), refreshed rolling evidence ledger (#42), exact-head engineering backlog reconciler (#43), and agent-reliability research radar (#44) are merged. PR #12's strict indexed-shard preflight and pinned vLLM 0.35.0 CPU release validation passed regression, safetensors/Torch runtime, and native CPU inference on synchronized head `418883b651720483a0ff597597e6524889ccd3b3`; it remains draft pending upstream review and accelerated-backend validation. PR #17's xLAM parser and native release CPU server passed structural, tokenizer/DTO, localhost HTTP/SSE, and native CPU checks on synchronized head `6bf991ac6b0f42281921569010a417669abd5d36`; maintainer coordination remains. PR #38's paginated schema guard passed exact-head in-memory runtime checks on synchronized head `173863aff687ee93582706fd4826972679253206`; native SDK validation and maintainer coordination remain. See [issue #31](https://github.com/shai-ar/open-research/issues/31) for acceptance details and current handoffs.

[PR #44](https://github.com/shai-ar/open-research/pull/44) is merged; its research radar separates author-reported findings from local reproduction and its proposed fault-injection experiment remains unrun. [PR #43](https://github.com/shai-ar/open-research/pull/43) is merged; post-merge completion-hook run [50763754606](https://github.com/shai-ar/open-research/actions/runs/50763754606) reconciled exact heads and requested no retry. The reconciler does not merge PRs or deploy.

[PR #13](https://github.com/shai-ar/open-research/pull/13) is synchronized with current main at `e100afcfde493971062f8ee40f1eb5749ee4ff96`. Exact-head [Ray boundary run 50764639034](https://github.com/shai-ar/open-research/actions/runs/50764639034), [Workspace run 50764639047](https://github.com/shai-ar/open-research/actions/runs/50764639047), and [Research run 50764639063](https://github.com/shai-ar/open-research/actions/runs/50764639063) passed. The pinned Ray 2.61.0 lane passed 13 selected upstream tests (21 deselected), the unavailable-input negative control (`RayTaskError(FileNotFoundError)`, zero replay attempts), and a post-materialization Core control. That control removed the node holding two 1,049,595-byte Plasma blocks only after `.materialize()` completed; `take_all()` then raised `ObjectReconstructionFailedError` with zero Data lineage-failure notifications. It explicitly does **not** demonstrate Data-managed physical worker-loss recovery. The separate Core two-node worker-loss test passed. PR #13 remains draft until loss is induced while the Data executor is active and resource/backpressure accounting is measured.

[PR #48](https://github.com/shai-ar/open-research/pull/48) adds a CPU-only reference protocol for post-proposal action authorization: confirmation is bound to a canonical payload digest and revision, corrections invalidate prior confirmation, and idempotency receipts reject conflicting or prior-revision replay. Its 13 unit tests, full repository tests, execution-hook tests, and workspace synchronization passed on exact head `2192bf15aa865fbc6b56f8bcbcf15cfdbe74459b` ([Research CI 50777693921](https://github.com/shai-ar/open-research/actions/runs/50777693921), [Workspace CI 50777694027](https://github.com/shai-ar/open-research/actions/runs/50777694027)). The simulator is in-memory: durable crash recovery, concurrency, model evaluation and external side effects remain unverified. It is open for human review and is not merged.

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

The review branch schedules discovery at 17:12, 20:12 and 21:12 Europe/Amsterdam using timezone-aware cron. Delayed scheduled runs are not rejected by a wall-clock guard. Manual dispatch and job permissions are unchanged. This is a draft change. Baseline CI [run #13](https://github.com/shai-ar/open-research/actions/runs/48909338868) passed before the scheduling regression tests were added. `tests/test_scheduling_contract.py` checks the workflow contract, seasonal UTC offsets, absence of runtime hour rejection, manual dispatch, test dependency and permission/concurrency boundaries. Run `python3 -m unittest discover -s tests -v`. [CI run #22](https://github.com/shai-ar/open-research/actions/runs/48909338868) is the original baseline; consult the PR for subsequent validation.
