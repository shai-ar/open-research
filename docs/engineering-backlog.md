# Engineering backlog reconciliation

Discovery slots are owned by the independent recovery watchdog (existing hourly schedule and successful-discovery completion hook). Engineering PRs are a different queue. This read-only planner tracks the eight owned lanes as of December 20, 2026: #12, #13, #17, #38, #40, #41, #42 and the reconciler itself (#43). Other open PRs targeting main are reported as enrollment-required, not silently excluded or granted retry rights; a full first page is flagged as an incomplete inventory. New lanes must be enrolled with specific repository, branch, expected CI jobs/steps and remaining human/runtime gates.

## State transitions

- `ci-pending`: await the next workflow completion; do not dispatch another run.
- `evidence-incomplete`: a required workflow/step is absent or not demonstrably passed; inspect, never assume green.
- `infrastructure-retry-eligible`: all failed jobs have evidence of a runner startup failure before real work; one failed-job retry is allowed. No retry for failed code, build, missing artifact, dependency or tests. Attempt 2 is terminal for automatic retry.
- `code-or-dependency-blocked`: diagnose/fix with a new reviewed commit or resolve the external prerequisite.
- `draft-runtime-gate`: the scoped checks pass, but the stated native/maintainer work remains.
- `human-review-required`, `changes-requested`, `human-approved-exact-head`: human review state of a non-draft exact head. Approval is not deployment or merge.
- `merged`: independently observed merged PR; no further action.

The completion hook re-evaluates the managed queue after existing CI and watchdog workflows complete; a reviewed change to this workflow on main or manual invocation also reconciles. No cron, production schedule, repository rules, branch protection, upstream state, or default-branch file is changed automatically. Every invocation emits a durable GitHub Actions summary, requests at most one retry, and never claims that an acknowledged retry is verified. Next workflow completion rechecks the exact head and actual named job steps. GitHub run attempt is the bounded retry counter, not a transaction guarantee: a transport-lost acknowledgement must be reconciled by reading current attempt/status, never blind retrying the POST in the same invocation. Workflow-level serialization and fresh reads reduce races. GitHub may cancel pending hooks; existing watchdog completions and manual invocation provide fallback.

A privileged hook only checks out reviewed main and never consumes triggering PR code/artifacts or injects event text into commands. Scope is a fixed same-repository branch/PR/path allowlist; fork or mismatched identities are rejected. The token can read contents/PRs and retry Actions jobs only; it cannot merge or publish state. The PR validation lane uses read-only permissions. No automated release or approval bypass. Independent source checks and human review remain required even with green CI.

Run local tests: `python3 -m unittest discover -s tests -p test_engineering_backlog.py -v`. Live read-only plan on GitHub Actions: `python3 tools/engineering_backlog.py`. Apply mode is restricted to the owned main workflow. Until the PR is reviewed and merged, the production completion hook is not active.
