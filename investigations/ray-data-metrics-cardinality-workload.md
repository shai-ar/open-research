# Ray Data metrics-cardinality workload

This harness advances [issue #51](https://github.com/shai-ar/open-research/issues/51) beyond the snapshot parser in [PR #52](https://github.com/shai-ar/open-research/pull/52). It starts a single-node Ray cluster bound to loopback, submits a fixed number of short Ray Data jobs in separate driver processes, and preserves raw Prometheus snapshots after each job and after an idle interval.

## Reproduction

Create a clean Python environment for each comparison and install the exact Ray release under test. Pin the same cardinality level in both environments; the default is explicitly `recommended`:

```bash
python3 -m pip install "ray[data]==2.53.0"
python3 -m unittest -v tests.test_ray_metrics_cardinality_workload
python3 experiments/ray_metrics_cardinality_workload.py \
  --expected-version 2.53.0 --cardinality-level recommended \
  --jobs 10 --idle-seconds 10 --fresh-cluster-control --allow-global-ray-stop \
  --output-dir artifacts/ray-metrics-2.53.0
```

**Isolation requirement:** Ray 2.61.0 `ray stop --force` enumerates and kills all Ray processes in the current PID namespace, not only the cluster started by this script ([pinned implementation](https://github.com/ray-project/ray/blob/ray-2.61.0/python/ray/scripts/scripts.py#L1358-L1526)). The harness therefore refuses to run unless `--allow-global-ray-stop` is supplied. Use that flag only inside a disposable container/VM with a private PID namespace; do not run it on a shared host or a machine with another Ray cluster. The harness also sets an isolated `RAY_TMPDIR` and passes the same `--temp-dir` to `ray start`.

Repeat in a fresh environment with `ray[data]==2.61.0` and a different output directory, keeping `--cardinality-level` identical and retaining the explicit cleanup acknowledgement. To measure the label-policy effect separately, repeat both releases with `legacy` and `low`; do not combine a version comparison with a cardinality-policy change.

The driver sets `RAY_metric_cardinality_level` before importing Ray, passes it to the cluster CLI and child driver processes, and records the explicit setting in `run.json`. Ray 2.59+ token authentication is generated in an isolated temporary HOME; the token is never printed or written to the artifact directory. The cluster and metrics listener are bound to 127.0.0.1. The script attempts `ray stop --force` during cleanup.

The artifact directory contains each raw `.prom` response and `run.json` with exact Ray version/commit, cardinality setting, UTC timestamps, byte count, sample-line count and SHA-256. Feed snapshots to the independent analyzer in PR #52 for label-set cardinality and histogram-family comparisons.

With `--fresh-cluster-control`, the harness stops the repeated-job cluster and starts a second independent cluster with the same Ray release, cardinality setting, ports and idle duration, but only one job. Its baseline/after-job/after-idle snapshots are recorded under `fresh-cluster-control/`; the parent `run.json` links the control metadata. This provides a fresh-cluster reference for distinguishing cluster-lifetime growth from per-job and parser effects. It is not a multi-node or production-scale reproduction.

For Ray releases that generate a metrics auth token (2.59+), the workload also probes the metrics endpoint once without an Authorization header and requires HTTP 401 or 403 before taking the authorized baseline. The status is recorded without persisting or printing the token. Older releases record the auth probe as not applicable.

## Acceptance and interpretation

- Compare baseline, every completed job, and post-idle snapshots with the same job count, payload, ports, idle duration and cardinality setting.
- Compare `legacy`, `recommended` and `low` as separate experimental factors. Ray documents `recommended` as dropping WorkerId and `low` as additionally dropping task/actor Name labels.
- Separate active gauges, cumulative counters and histogram buckets; do not treat every exposition line as an independent retained series without family-aware analysis.
- A disappearing endpoint series does not imply that a Prometheus TSDB has deleted already-ingested samples.
- Series count and scrape payload do not measure Ray process memory, OpenTelemetry SDK retention, Prometheus TSDB retention or dashboard-agent CPU. Those require separate measurements.
- The harness is a single-node CPU workload, not a 270-node autoscaling reproduction. No cluster result is claimed until both pinned runs complete and raw artifacts are inspected.

Ray 2.61.0 was released on 2026-12-05. Its release notes make token authentication the default and require the token on Prometheus endpoints. See the [release notes](https://github.com/ray-project/ray/releases/tag/ray-2.61.0), [system metrics documentation](https://docs.ray.io/en/latest/ray-observability/reference/system-metrics.html), [upstream cardinality issue #59997](https://github.com/ray-project/ray/issues/59997), and [source-side filtering discussion #65029](https://github.com/ray-project/ray/issues/65029).


## Bounded scrape input

Each scrape read is capped at 16 MiB by default (`--max-snapshot-bytes` can lower or raise the limit). The reader requests at most limit + 1 bytes and rejects oversized responses before writing a snapshot, preventing an unexpectedly large local endpoint response from consuming unbounded memory or disk. The configured cap is recorded in `run.json`; this is an input-safety bound, not a claim about Ray's own metric cardinality.
