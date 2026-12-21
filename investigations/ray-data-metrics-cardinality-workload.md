# Ray Data metrics-cardinality workload

This harness advances [issue #51](https://github.com/shai-ar/open-research/issues/51) beyond the snapshot parser in [PR #52](https://github.com/shai-ar/open-research/pull/52). It starts a single-node Ray cluster bound to loopback, submits a fixed number of short Ray Data jobs from separate driver processes, and preserves raw Prometheus snapshots after each completed job and after an idle interval.

## Reproduction

Create a clean Python environment for each comparison and install the exact Ray release under test (the initial comparison is 2.53.0 versus 2.61.0). Run:

\`\`\`bash
python3 -m pip install "ray[data]==2.53.0"
python3 -m unittest -v tests.test_ray_metrics_cardinality_workload
python3 experiments/ray_metrics_cardinality_workload.py \\
  --expected-version 2.53.0 --jobs 10 --idle-seconds 10 \\
  --output-dir artifacts/ray-metrics-2.53.0
\`\`\`

Repeat in a fresh environment with \`ray[data]==2.61.0\` and a different output directory. Ray 2.59+ token authentication is generated in an isolated temporary HOME; the token is never printed or written to the artifact directory. The cluster and metrics listener are explicitly bound to 127.0.0.1. The script always attempts \`ray stop --force\` during cleanup.

The artifact directory contains each raw \`.prom\` response and \`run.json\` with exact Ray version/commit, UTC timestamps, byte count, sample-line count and SHA-256. Feed the snapshots to the independent analyzer in PR #52 for label-set cardinality and histogram-family comparisons.

## Acceptance and interpretation

- Compare baseline, each completed job, and post-idle snapshots; use the same job count, payload, ports and idle duration across versions.
- Separate active gauges, cumulative counters and histogram buckets; do not treat every line as an independent retained series without family-aware analysis.
- A disappearing endpoint series does not imply that a Prometheus TSDB has deleted already-ingested samples.
- Series count and scrape payload do not measure Ray process memory, OpenTelemetry SDK retention, Prometheus TSDB retention or dashboard-agent CPU. Those require separate measurements.
- The harness is a single-node CPU workload, not a 270-node autoscaling reproduction. No cluster result is claimed until both pinned runs complete and raw artifacts are inspected.

Ray 2.61.0 was released on 2026-12-05. Its release notes make token authentication the default and require the token on Prometheus endpoints; the harness handles the local token without exposing it. See the [release notes](https://github.com/ray-project/ray/releases/tag/ray-2.61.0), [upstream cardinality issue #59997](https://github.com/ray-project/ray/issues/59997), and [source-side filtering discussion #65029](https://github.com/ray-project/ray/issues/65029).
