"""Run pinned upstream Ray Data lineage fault-injection tests against Ray 2.61.0.

The upstream tests inject ObjectLostError at the DataOpTask output-read boundary.
They exercise Data-managed replay, not physical worker death or production recovery.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import ray
import ray.data

EXPECTED_RAY_VERSION = "2.61.0"
EXPECTED_RAY_COMMIT = "57eb4449db0fd947ffd304817e4e063bcf7adeb3"
EXPECTED_TEST_BLOB = "a3651eac4ca306bad28b72e8a240da67b83db46a"


def git(source: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(source), *args], text=True, stderr=subprocess.STDOUT
    ).strip()


def under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def unavailable_read_negative_control() -> None:
    """A read input that disappears after planning must not open a lineage replay."""
    import tempfile

    from ray.data import DataContext
    from ray.data._internal.execution.lineage_tracker import LineageTracker
    from ray.job_config import JobConfig

    with tempfile.TemporaryDirectory() as temp_dir:
        input_path = Path(temp_dir) / "planned-then-missing.bin"
        input_path.write_bytes(b"reproducible missing-input fixture")
        failed_tasks = []
        original_register_failed = LineageTracker.register_task_failed

        def record_failed(self, lineage_task_id, reconstruction_plan_id=None):
            failed_tasks.append(lineage_task_id)
            return original_register_failed(self, lineage_task_id, reconstruction_plan_id)

        LineageTracker.register_task_failed = record_failed
        try:
            ray.init(
                num_cpus=2,
                include_dashboard=False,
                log_to_driver=False,
                job_config=JobConfig(_disable_job_level_lineage_reconstruction=True),
            )
            if not DataContext.get_current().enable_ray_data_reconstruction:
                raise AssertionError("negative control did not enable Ray Data reconstruction")
            dataset = ray.data.read_binary_files(str(input_path))
            input_path.unlink()
            try:
                dataset.take_all()
            except Exception as exc:
                if "FileNotFoundError" not in repr(exc):
                    raise AssertionError(
                        f"missing input did not preserve FileNotFoundError: {exc!r}"
                    ) from exc
                error_type = type(exc).__name__
            else:
                raise AssertionError("missing input unexpectedly succeeded")
            if failed_tasks:
                raise AssertionError(
                    f"unavailable input opened lineage reconstruction: {failed_tasks!r}"
                )
            print(
                json.dumps(
                    {
                        "unavailable_read_error": error_type,
                        "lineage_reconstruction_attempts": len(failed_tasks),
                        "input_deleted_after_plan": True,
                    },
                    sort_keys=True,
                ),
                flush=True,
            )
        finally:
            ray.shutdown()
            LineageTracker.register_task_failed = original_register_failed


def post_materialization_core_durability_control() -> None:
    """Show that post-materialization reads use Core retrieval, not Data replay."""
    import signal
    import time

    from ray.cluster_utils import Cluster
    from ray.data import DataContext
    from ray.data._internal.execution.lineage_tracker import LineageTracker
    from ray.experimental import get_object_locations
    from ray.job_config import JobConfig

    def timeout_handler(_signum, _frame):
        raise TimeoutError("post-materialization Core durability control exceeded 180 seconds")

    previous_handler = signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(180)
    cluster = Cluster()
    failed_tasks = []
    original_register_failed = LineageTracker.register_task_failed
    try:
        memory = 128 * 1024 * 1024
        cluster.add_node(
            num_cpus=0,
            object_store_memory=memory,
            include_dashboard=False,
        )
        victim_worker = cluster.add_node(
            num_cpus=2,
            object_store_memory=memory,
            resources={"lineage_probe": 1},
        )
        ray.init(
            address=cluster.address,
            log_to_driver=False,
            job_config=JobConfig(_disable_job_level_lineage_reconstruction=True),
        )
        if not DataContext.get_current().enable_ray_data_reconstruction:
            raise AssertionError("Core control did not enable the Ray Data reconstruction context")

        def record_failed(self, lineage_task_id, reconstruction_plan_id=None):
            failed_tasks.append(lineage_task_id)
            return original_register_failed(self, lineage_task_id, reconstruction_plan_id)

        LineageTracker.register_task_failed = record_failed

        # Ray 2.61.0 keeps objects smaller than 100 KB in the in-memory
        # store; get_object_locations documents node_ids=[] for those values.
        # Make each output block comfortably exceed that threshold so the
        # victim-only assertion tests Plasma placement, not small-object behavior.
        payload_bytes_per_row = 64 * 1024

        def identity(batch):
            # Ray Data map_batches passes a column mapping; len(batch) counts
            # columns, not rows. Derive the row count from the id column so every
            # Arrow column has the same length.
            row_count = len(batch["id"])
            batch["placement_probe_payload"] = [
                "x" * payload_bytes_per_row for _ in range(row_count)
            ]
            return batch

        materialized = (
            ray.data.range(32, override_num_blocks=2)
            .map_batches(
                identity,
                batch_size=16,
                resources={"lineage_probe": 1},
            )
            .materialize()
        )
        if materialized.num_blocks() != 2:
            raise AssertionError(f"expected two materialized blocks, got {materialized.num_blocks()}")
        refs = [
            entry.ref
            for bundle in materialized.iter_internal_ref_bundles()
            for entry in bundle.blocks
        ]
        if len(refs) != 2:
            raise AssertionError(f"expected two output refs, got {len(refs)}")
        worker_nodes = [
            node
            for node in ray.nodes()
            if node["Alive"] and node["Resources"].get("lineage_probe") == 1
        ]
        if len(worker_nodes) != 1:
            raise AssertionError(f"expected one producer worker, got {worker_nodes!r}")
        victim_id = worker_nodes[0]["NodeID"]
        locations = get_object_locations(refs)
        expected_minimum_bytes = 100 * 1024
        if not all(
            ref in locations
            and locations[ref]["object_size"] >= expected_minimum_bytes
            and locations[ref]["node_ids"] == [victim_id]
            for ref in refs
        ):
            raise AssertionError(
                "output blocks were not proven Plasma-resident only on the victim "
                f"(minimum_bytes={expected_minimum_bytes}, locations={locations!r})"
            )

        cluster.remove_node(victim_worker, allow_graceful=False)
        replacement_worker = cluster.add_node(
            num_cpus=2,
            object_store_memory=memory,
            resources={"lineage_probe": 1},
        )
        replacement_id = replacement_worker.node_id
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if any(
                node["Alive"] and node["NodeID"] == replacement_id
                for node in ray.nodes()
            ):
                break
            time.sleep(0.1)
        else:
            raise AssertionError("replacement producer worker did not join the Ray cluster")

        try:
            materialized.take_all()
        except ray.exceptions.ObjectReconstructionFailedError as exc:
            retrieval_error = type(exc).__name__
        else:
            raise AssertionError(
                "post-materialization Core retrieval unexpectedly succeeded; "
                "the control requires Core lineage reconstruction to remain disabled"
            )
        if failed_tasks:
            raise AssertionError(
                "post-materialization retrieval unexpectedly entered the active "
                f"Ray Data replay path: {failed_tasks!r}"
            )

        print(
            json.dumps(
                {
                    "victim_node": victim_id,
                    "replacement_node": replacement_id,
                    "output_blocks": len(refs),
                    "output_object_sizes": [locations[ref]["object_size"] for ref in refs],
                    "payload_bytes_per_row": payload_bytes_per_row,
                    "lifecycle": "materialize_completed_before_node_loss",
                    "core_retrieval_error": retrieval_error,
                    "data_lineage_failure_notifications": len(failed_tasks),
                    "data_managed_replay_observed": False,
                },
                sort_keys=True,
            ),
            flush=True,
        )
    finally:
        LineageTracker.register_task_failed = original_register_failed
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous_handler)
        ray.shutdown()
        cluster.shutdown()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    args = parser.parse_args()
    source = args.source_dir.resolve()
    ray_source = source / "python" / "ray"
    test_file = ray_source / "data" / "tests" / "test_lineage_reconstruction.py"
    if not test_file.is_file():
        raise SystemExit(f"upstream test file missing: {test_file}")

    source_commit = git(source, "rev-parse", "HEAD")
    test_blob = git(source, "rev-parse", f"HEAD:{test_file.relative_to(source)}")
    if source_commit != EXPECTED_RAY_COMMIT:
        raise SystemExit(f"Ray source commit mismatch: {source_commit}")
    if test_blob != EXPECTED_TEST_BLOB:
        raise SystemExit(f"upstream test blob mismatch: {test_blob}")
    if ray.__version__ != EXPECTED_RAY_VERSION or ray.__commit__ != EXPECTED_RAY_COMMIT:
        raise SystemExit(
            f"installed Ray mismatch: {ray.__version__} {ray.__commit__}"
        )

    installed_ray = Path(ray.__file__).resolve()
    installed_data = Path(ray.data.__file__).resolve()
    if under(installed_ray, ray_source) or under(installed_data, ray_source):
        raise SystemExit("source checkout shadowed the installed release wheel")

    # Keep the release wheel's implementation first on each package path while
    # exposing only the upstream test/fixture packages from the immutable source.
    ray.__path__.append(str(ray_source))
    ray.data.__path__.append(str(ray_source / "data"))

    expected_sources = {
        "ray.tests.conftest": ray_source / "tests" / "conftest.py",
        "ray.data.tests.conftest": ray_source / "data" / "tests" / "conftest.py",
    }
    resolved = {}
    for module, expected in expected_sources.items():
        spec = importlib.util.find_spec(module)
        if spec is None or spec.origin is None:
            raise SystemExit(f"cannot resolve upstream fixture module: {module}")
        actual = Path(spec.origin).resolve()
        if actual != expected.resolve():
            raise SystemExit(f"fixture source mismatch for {module}: {actual}")
        resolved[module] = str(actual)

    report = {
        "ray_version": ray.__version__,
        "ray_commit": ray.__commit__,
        "source_commit": source_commit,
        "test_blob": test_blob,
        "installed_ray": str(installed_ray),
        "installed_data": str(installed_data),
        "fixture_sources": resolved,
        "test_file": str(test_file),
    }
    print(json.dumps(report, sort_keys=True), flush=True)

    import pytest

    exit_code = int(
        pytest.main(
            [
                str(test_file),
                "-q",
                "--disable-warnings",
                "--maxfail=1",
                "-k",
                "test_flag_off_disables_data_lineage_reconstruction or "
                "test_iter_batches_reconstruction_matches_baseline or "
                "test_two_losses_under_one_seed_match_baseline or "
                "test_preserve_order_disables_reconstruction or "
                "test_unsupported_plan_disables_reconstruction or "
                "test_lost_child_reconstructs_across_graph_shapes",
            ]
        )
    )
    if exit_code == 0:
        unavailable_read_negative_control()
        post_materialization_core_durability_control()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
