# Ray metrics cardinality: pinned release comparison

## Question

How do exported Prometheus metric-family and unique-series counts change across Ray 2.53.0 and 2.61.0 under the same small CPU workload and the same documented cardinality setting?

This is a controlled comparison of exported exposition snapshots, not a memory-retention benchmark.

## Reproduction

The pull-request workflow runs one isolated job per version. Each version executes inside a separate disposable Docker container with a private PID namespace, two CPU cores, 7 GiB memory and 1 GiB shared memory. The workload is 10 short Ray Data jobs over 256 rows, four blocks, followed by a 10-second idle interval. Both runs set `RAY_metric_cardinality_level=recommended` before importing Ray and use the same snapshot byte cap.

The runner requires Docker and Python 3.11 inside the container. The default extra is required because Ray's dashboard agent provides the Prometheus metrics endpoint; the data extra provides the Ray Data dependencies. The workflow installs the exact Ray release with:

```sh
python -m pip install "ray[default,data]==$RAY_VERSION"
```

The workload command is:

```sh
python experiments/ray_metrics_cardinality_workload.py \
  --expected-version "$RAY_VERSION" \
  --cardinality-level recommended \
  --jobs 10 --idle-seconds 10 --timeout 90 \
  --output-dir "artifacts/ray-$RAY_VERSION" \
  --allow-global-ray-stop
```

The explicit cleanup acknowledgement is confined to the ephemeral container's private PID namespace. It must not be used on a shared host or a developer machine with unrelated Ray processes.

## Evidence integrity and comparison

Each run preserves raw Prometheus snapshots and a `run.json` manifest containing the exact Ray version/commit, cardinality setting, workload parameters, byte/sample counts and SHA-256 digests. The comparator verifies the digests and matched workload parameters before parsing snapshots with the repository's dependency-free Prometheus parser.

The comparison reports sample lines, unique series, metric families, label cardinalities, dataset/operator pairs and histogram sample lines for baseline, per-job and idle snapshots. The two versions are run on separate ephemeral containers; no statistical significance or performance claim is inferred from one run per version.

## Acceptance criteria

- Both pinned Ray versions install and start successfully in isolated CPU containers.
- The loopback metrics endpoint is readable and every snapshot is within the configured 16 MiB limit.
- Every raw snapshot SHA-256 matches its manifest.
- Both runs have identical workload/cardinality parameters and identical snapshot labels.
- The comparator emits version-by-version metrics and baseline-to-idle deltas.

## Observed result — 2026-12-21

Exact-head workflow [50924916550](https://github.com/shai-ar/open-research/actions/runs/50924916550) completed both pinned runtime jobs, verified every raw snapshot SHA-256, and passed the matched-parameter comparison. Ray commits were `0de211850589aea71f842873bc32574c702ab492` (2.53.0) and `57eb4449db0fd947ffd304817e4e063bcf7adeb3` (2.61.0).

| Snapshot | Ray 2.53.0 unique series | Ray 2.61.0 unique series | 2.61.0 minus 2.53.0 |
|---|---:|---:|---:|
| Baseline | 53 | 677 | +624 |
| After job 10 | 2,569 | 5,934 | +3,365 |
| After 10-second idle | 3,094 | 5,062 | +1,968 |

At the after-idle scrape, 2.61.0 exposed 249 metric families and 2,056,212 bytes; 2.53.0 exposed 195 families and 1,211,339 bytes. The single observed run therefore had 1,968 more unique series (+63.6%), 54 more families, and 844,873 more exposition bytes (+69.8%) on 2.61.0.

The baseline was already different (677 versus 53 series), so the observed cross-version difference cannot be attributed solely to workload-generated series. The run is one sample per release, and scrape timing/state is not a controlled statistical benchmark. No claim is made that one release is inherently more memory-intensive or less reliable.

**Raw evidence:** [workflow run and downloadable artifacts](https://github.com/shai-ar/open-research/actions/runs/50924916550/artifacts/17489674172). The comparison artifact contains the integrity-checked per-snapshot report; the two runtime artifacts preserve the raw Prometheus exposition and `run.json` SHA-256 manifests (14-day retention).

## Limitations

A Prometheus series count is not process-memory retention or Prometheus TSDB retention. The single-node CPU workload does not establish multi-node scaling, production behavior, or causal attribution to a specific Ray component. The result is a reproducible comparative observation, not a vendor-neutral performance ranking.
