# Open Research

An independent initiative by shai-ar to advance AI engineering, security, reliability, performance and reproducibility through meaningful open-source collaboration.

## Workflow

Discover → verify → reproduce → investigate → test → propose upstream → document outcomes.

Hourly research and engineering worker at :10 Europe/Amsterdam; consolidated daily radar target: 17:00. Prioritize maintainer needs, reproducible evidence and sustained collaboration over contribution counts.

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

Recovery tracking: [issue #5](https://github.com/shai-ar/open-research/issues/5). Worker 3 owns the independent scheduling review; the specialist retains report outbox and recovery implementation ownership.
