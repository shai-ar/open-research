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

## Limitations

A Prometheus series count is not process-memory retention or Prometheus TSDB retention. The single-node CPU workload does not establish multi-node scaling, production behavior, or causal attribution to a specific Ray component. The result is a reproducible comparative observation, not a vendor-neutral performance ranking.
