# Ray Data job configuration inside map workers

**Research date:** 2026-12-24  
**Runtime pin:** Ray 2.61.0, signed release commit 57eb4449db0fd947ffd304817e4e063bcf7adeb3, CPython 3.11.18 in CI.

## Problem

Ray Data 2.61.0 lineage reconstruction is experimental and opt-in. The official guide requires setting JobConfig(_disable_job_level_lineage_reconstruction=True) at ray.init(); DataContext.enable_ray_data_reconstruction reflects that job-level setting and must not be mutated directly. Existing internal smoke coverage checks the driver and a generic Ray remote task. This test closes the narrower propagation question for an actual Ray Data map worker.

## Experiment

experiments/ray261_data_worker_context.py starts two isolated local CPU jobs against the exact release:

1. Default job config (Core lineage enabled, Data lineage disabled).
2. Explicit job config disabling Core lineage, which enables Data lineage.

Each job maps 32 rows over four blocks. The map UDF reads DataContext.get_current().enable_ray_data_reconstruction inside the Data worker and returns the observed flag with each row. The driver independently reads the same property. The test requires the driver and every Data worker to agree with the requested setting, and verifies all row IDs exactly once.

## Reproduction and acceptance

    python experiments/ray261_data_worker_context.py

The CI workflow .github/workflows/ray-generator-loss-contract.yml installs ray[data]==2.61.0, verifies the environment with pip check, records pip freeze, and runs this test after the existing generator-routing contract.

Acceptance: default job yields False on driver and all Data map workers; explicit job-level opt-in yields True on driver and all Data map workers; both cases return IDs 0–31 exactly once. No object loss, node removal, retry, or physical replay is performed.

## Prior art and limitations

The official [Ray 2.61.0 fault-tolerance guide](https://docs.ray.io/en/latest/data/fault-tolerance.html) documents the job-level switch, supported map-only plans, unsupported operators, and reconstruction logging. Upstream [Ray PR #68903](https://github.com/ray-project/ray/pull/68903) is a separate producer-failure identity candidate. This experiment neither duplicates that patch nor tests its physical-loss behavior.

This is a configuration-propagation test, not a recovery benchmark. It does not prove that a lost block is reconstructed, that every worker-pool implementation shares the same behavior, or that a physical worker-loss teardown is safe. The DataContext property and JobConfig setting are experimental/private-underscore surfaces and may change between Ray releases.

## Enterprise relevance

A distributed training or batch-inference deployment must not silently run with a different recovery policy on workers than the driver expects. This test gives operators a release-pinned, non-destructive check before enabling Data-managed lineage in a real workload. It does not replace workload-specific replay, resource, latency, or exactly-once acceptance.
