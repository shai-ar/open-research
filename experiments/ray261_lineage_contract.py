"""Verify Ray 2.61.0 job-level Ray Data lineage configuration on CPU.

This is a release-contract smoke test, not a node-loss/recovery benchmark.
"""
from __future__ import annotations

import json
import time

import ray
from ray.data import DataContext
from ray.job_config import JobConfig

EXPECTED_VERSION = "2.61.0"
EXPECTED_COMMIT = "57eb4449db0fd947ffd304817e4e063bcf7adeb3"
ROWS = 64
BLOCKS = 4


def transform(batch):
    return {"id": batch["id"] + 1}


@ray.remote
def worker_reconstruction_flag():
    return DataContext.get_current().enable_ray_data_reconstruction


def run_pipeline():
    started = time.perf_counter()
    rows = ray.data.range(ROWS, override_num_blocks=BLOCKS).map_batches(
        transform, batch_size=8
    ).take_all()
    elapsed = time.perf_counter() - started
    actual = sorted(row["id"] for row in rows)
    expected = list(range(1, ROWS + 1))
    if actual != expected:
        raise AssertionError(f"row mismatch: {actual!r}")
    return {"rows": len(rows), "blocks": BLOCKS, "elapsed_seconds": elapsed}


def main():
    if ray.__version__ != EXPECTED_VERSION:
        raise AssertionError(f"Ray version mismatch: {ray.__version__}")
    if ray.__commit__ != EXPECTED_COMMIT:
        raise AssertionError(f"Ray commit mismatch: {ray.__commit__}")

    report = {"ray_version": ray.__version__, "ray_commit": ray.__commit__}
    try:
        ray.init(num_cpus=2, include_dashboard=False, log_to_driver=False)
        default_flag = DataContext.get_current().enable_ray_data_reconstruction
        if default_flag:
            raise AssertionError("baseline unexpectedly enables Ray Data reconstruction")
        report["default_context_enabled"] = default_flag
        report["baseline"] = run_pipeline()
    finally:
        ray.shutdown()

    try:
        ray.init(
            num_cpus=2,
            include_dashboard=False,
            log_to_driver=False,
            job_config=JobConfig(_disable_job_level_lineage_reconstruction=True),
        )
        driver_flag = DataContext.get_current().enable_ray_data_reconstruction
        worker_flag = ray.get(worker_reconstruction_flag.remote())
        if driver_flag is not True or worker_flag is not True:
            raise AssertionError(
                f"job setting did not propagate: driver={driver_flag}, worker={worker_flag}"
            )
        report["job_config_driver_enabled"] = driver_flag
        report["job_config_worker_enabled"] = worker_flag
        report["lineage_candidate"] = run_pipeline()
    finally:
        ray.shutdown()

    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
