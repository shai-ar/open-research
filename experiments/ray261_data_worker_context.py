"""Verify Ray 2.61.0 job-level lineage configuration inside Ray Data map workers.

This is a non-destructive CPU configuration-propagation contract, not a
worker-loss or lineage-replay benchmark.
"""
from __future__ import annotations

import json
import os

import ray
from ray.data import DataContext
from ray.job_config import JobConfig

EXPECTED_VERSION = "2.61.0"
EXPECTED_COMMIT = "57eb4449db0fd947ffd304817e4e063bcf7adeb3"
ROWS = 32
BLOCKS = 4


def inspect_worker(row):
    return {
        "id": row["id"],
        "lineage_enabled": DataContext.get_current().enable_ray_data_reconstruction,
        "worker_pid": os.getpid(),
    }


def run_case(enabled: bool) -> dict:
    try:
        ray.init(
            num_cpus=2,
            include_dashboard=False,
            log_to_driver=False,
            job_config=JobConfig(
                _disable_job_level_lineage_reconstruction=enabled
            ),
        )
        driver_flag = DataContext.get_current().enable_ray_data_reconstruction
        rows = (
            ray.data.range(ROWS, override_num_blocks=BLOCKS)
            .map(inspect_worker)
            .take_all()
        )
        ids = sorted(row["id"] for row in rows)
        worker_flags = sorted({row["lineage_enabled"] for row in rows})
        worker_pids = sorted({row["worker_pid"] for row in rows})
        if driver_flag is not enabled:
            raise AssertionError(
                f"driver flag mismatch: expected {enabled}, got {driver_flag}"
            )
        if ids != list(range(ROWS)):
            raise AssertionError(f"row mismatch: expected 0..{ROWS - 1}, got {ids!r}")
        if worker_flags != [enabled]:
            raise AssertionError(
                f"Data worker flag mismatch: expected {[enabled]}, got {worker_flags!r}"
            )
        return {
            "requested": enabled,
            "driver_flag": driver_flag,
            "worker_flags": worker_flags,
            "worker_processes": len(worker_pids),
            "rows": len(rows),
        }
    finally:
        ray.shutdown()


def main() -> None:
    if ray.__version__ != EXPECTED_VERSION or ray.__commit__ != EXPECTED_COMMIT:
        raise SystemExit(
            f"expected Ray {EXPECTED_VERSION} {EXPECTED_COMMIT}, "
            f"got {ray.__version__} {ray.__commit__}"
        )
    report = {
        "ray_version": ray.__version__,
        "ray_commit": ray.__commit__,
        "default_job": run_case(False),
        "data_lineage_job": run_case(True),
        "loss_injection": False,
        "physical_replay_claim": False,
    }
    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
