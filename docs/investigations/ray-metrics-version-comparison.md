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

## Observed runs — 2026-12-21

Two exact-code runs completed successfully with matched parameters, raw snapshot SHA-256 verification and comparison:

- First run [50924916550](https://github.com/shai-ar/open-research/actions/runs/50924916550), Ray 2.53.0/2.61.0 commits `0de211850589aea71f842873bc32574c702ab492` / `57eb4449db0fd947ffd304817e4e063bcf7adeb3`; [raw artifacts and report](https://github.com/shai-ar/open-research/actions/runs/50924916550/artifacts/17489674172).
- Second run [50925399783](https://github.com/shai-ar/open-research/actions/runs/50925399783), same commits and parameters; [2.53.0 raw artifact](https://github.com/shai-ar/open-research/actions/runs/50925399783/artifacts/17491593205), [2.61.0 raw artifact](https://github.com/shai-ar/open-research/actions/runs/50925399783/artifacts/17491558443), [comparison report](https://github.com/shai-ar/open-research/actions/runs/50925399783/artifacts/17491546278).

### Unique Prometheus series

| Run | Snapshot | Ray 2.53.0 | Ray 2.61.0 | Difference |
|---|---|---:|---:|---:|
| First | Baseline | 53 | 677 | +624 |
| First | After job 10 | 2,569 | 5,934 | +3,365 |
| First | After idle | 3,094 | 5,062 | +1,968 |
| Second | Baseline | 53 | 677 | +624 |
| Second | After job 10 | 3,722 | 4,957 | +1,235 |
| Second | After idle | 3,098 | 4,391 | +1,293 |

After idle, both runs exposed 195 metric families on Ray 2.53.0 and 249 on Ray 2.61.0. Exposition bytes were 1,211,339 vs 2,056,212 in the first run and 1,212,287 vs 1,779,705 in the second.

The after-idle series difference was consistently positive in these two observations (1,293–1,968 more series on 2.61.0), while its magnitude varied. The 2.53.0 after-idle series count was stable (3,094–3,098); 2.61.0 varied (4,391–5,062). Baseline counts were also consistently different (53 vs 677), so the observed cross-version difference cannot be attributed solely to workload-generated series. The variation reinforces that this is a small observational comparison, not a statistically controlled benchmark or proof of a release-wide regression.


## Limitations

A Prometheus series count is not process-memory retention or Prometheus TSDB retention. The single-node CPU workload does not establish multi-node scaling, production behavior, or causal attribution to a specific Ray component. The result is a reproducible comparative observation, not a vendor-neutral performance ranking.
