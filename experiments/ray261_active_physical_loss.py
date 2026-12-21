"""Inject physical worker loss while Ray Data is consuming a tracked task output.

Pinned to the Ray 2.61.0 CPU release. The driver gates DataOpTask after its
first block ref is pulled but before its metadata ref is consumed, verifies
victim-only Plasma placement, removes that node, and then lets the live
streaming executor continue. This is intentionally separate from loss after
Dataset.materialize() has completed.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import threading
import time

import ray
from ray.cluster_utils import Cluster
from ray.data._internal.execution.interfaces.physical_operator import DataOpTask
from ray.data._internal.execution.lineage_tracker import LineageTracker
from ray.experimental import get_object_locations
from ray.job_config import JobConfig

EXPECTED_VERSION = "2.61.0"
EXPECTED_COMMIT = "57eb4449db0fd947ffd304817e4e063bcf7adeb3"
ROWS = 16
PAYLOAD_BYTES = 64 * 1024
GATE_TIMEOUT_S = 60
REPLACEMENT_TIMEOUT_S = 30


def produce(batch):
    # A shared local fixture path is used only by this isolated single-host
    # Cluster test. Each execution appends one line so replay is observable.
    with open(os.environ["RAY_ACTIVE_LOSS_ATTEMPTS"], "a", encoding="utf-8") as f:
        f.write("attempt\n")
        f.flush()
        os.fsync(f.fileno())
    return {
        "id": batch["id"],
        "payload": ["x" * PAYLOAD_BYTES for _ in range(len(batch["id"]))],
    }


def main() -> int:
    if ray.__version__ != EXPECTED_VERSION or ray.__commit__ != EXPECTED_COMMIT:
        raise SystemExit(
            f"expected Ray {EXPECTED_VERSION} {EXPECTED_COMMIT}, "
            f"got {ray.__version__} {ray.__commit__}"
        )

    gate = threading.Event()
    release = threading.Event()
    state = {"used": False, "error": None, "task": None, "block_ref": None}
    lineage_events = []
    attempts_fd, attempts_name = tempfile.mkstemp(prefix="ray-active-loss-", suffix=".txt")
    os.close(attempts_fd)
    attempts_path = Path(attempts_name)
    os.environ["RAY_ACTIVE_LOSS_ATTEMPTS"] = str(attempts_path)

    original_on_data_ready = DataOpTask.on_data_ready
    original_register_failed = LineageTracker.register_task_failed

    def record_failed(self, lineage_task_id, reconstruction_plan_id=None):
        lineage_events.append(
            {"lineage_task_id": lineage_task_id, "plan_id": reconstruction_plan_id}
        )
        return original_register_failed(self, lineage_task_id, reconstruction_plan_id)

    def gated_on_data_ready(self, max_bytes_to_read, metadata_fetcher):
        # The source ReadRange operator also uses DataOpTask. Gate only the
        # payload-bearing MapBatches output, not the small inline source block.
        if (
            not state["used"]
            and self.is_lineage_tracked
            and "MapBatches" in self.operator_name
        ):
            original_callback = self._block_ready_callback

            def block_ready(ref):
                original_callback(ref)
                if state["used"]:
                    return
                locations = get_object_locations([ref])
                location = locations.get(ref)
                if (
                    location is None
                    or location.get("object_size", 0) < 100 * 1024
                    or location.get("node_ids") != [victim.node_id]
                ):
                    return
                state["used"] = True
                state["task"] = self
                state["block_ref"] = ref
                state["lineage_task_id"] = self.lineage_task_id
                state["operator_name"] = self.operator_name
                state["task_was_active"] = not self.is_drained()
                state["locations"] = location
                gate.set()
                if not release.wait(GATE_TIMEOUT_S):
                    raise TimeoutError("active DataOpTask loss gate was not released")
                if state["error"] is not None:
                    raise RuntimeError(f"physical-loss controller failed: {state['error']}")

            self._block_ready_callback = block_ready
            try:
                return original_on_data_ready(self, max_bytes_to_read, metadata_fetcher)
            finally:
                self._block_ready_callback = original_callback

        return original_on_data_ready(self, max_bytes_to_read, metadata_fetcher)

    cluster = Cluster()
    victim = None
    controller = None
    rows = None
    try:
        memory = 256 * 1024 * 1024
        cluster.add_node(
            num_cpus=0,
            object_store_memory=memory,
            include_dashboard=False,
        )
        victim = cluster.add_node(
            num_cpus=2,
            object_store_memory=memory,
            resources={"lineage_probe": 1},
            include_dashboard=False,
        )
        ray.init(
            address=cluster.address,
            log_to_driver=False,
            job_config=JobConfig(_disable_job_level_lineage_reconstruction=True),
        )
        from ray.data import DataContext

        if not DataContext.get_current().enable_ray_data_reconstruction:
            raise AssertionError("Ray Data job-level reconstruction is not enabled")
        DataContext.get_current().max_errored_blocks = 0

        def remove_and_replace():
            try:
                if not gate.wait(GATE_TIMEOUT_S):
                    raise TimeoutError("no tracked DataOpTask output reached the loss gate")
                task = state["task"]
                if task is None or not task.is_lineage_tracked or not state["task_was_active"]:
                    raise AssertionError("loss gate did not capture a live tracked DataOpTask")
                if task.pending_block_ref != state["block_ref"]:
                    raise AssertionError("captured block ref is not the task's pending output")
                location = state.get("locations")
                if location is None:
                    raise AssertionError("active map output placement was not captured")
                cluster.remove_node(victim, allow_graceful=False)
                replacement = cluster.add_node(
                    num_cpus=2,
                    object_store_memory=memory,
                    resources={"lineage_probe": 1},
                    include_dashboard=False,
                )
                state["replacement_node"] = replacement.node_id
                deadline = time.monotonic() + REPLACEMENT_TIMEOUT_S
                while time.monotonic() < deadline:
                    if any(
                        node["Alive"] and node["NodeID"] == replacement.node_id
                        for node in ray.nodes()
                    ):
                        state["replacement_joined"] = True
                        break
                    time.sleep(0.1)
                else:
                    raise TimeoutError("replacement producer node did not join")
            except Exception as exc:  # noqa: BLE001
                state["error"] = f"{type(exc).__name__}: {exc}"
            finally:
                release.set()

        DataOpTask.on_data_ready = gated_on_data_ready
        LineageTracker.register_task_failed = record_failed
        controller = threading.Thread(target=remove_and_replace, daemon=True)
        controller.start()

        dataset = ray.data.range(ROWS, override_num_blocks=1).map_batches(
            produce,
            batch_size=ROWS,
            resources={"lineage_probe": 1},
            max_retries=0,
        )
        rows = dataset.take_all()
        controller.join(GATE_TIMEOUT_S + REPLACEMENT_TIMEOUT_S)
        if controller.is_alive():
            raise TimeoutError("physical-loss controller did not finish")
        if state["error"] is not None:
            raise AssertionError(state["error"])
        if not state["used"] or not state.get("replacement_joined"):
            raise AssertionError(f"physical-loss gate incomplete: {state!r}")

        actual = sorted(int(row["id"]) for row in rows)
        expected = list(range(ROWS))
        if actual != expected or len(actual) != len(set(actual)):
            raise AssertionError(
                f"reconstructed rows differ: expected={expected!r}, actual={actual!r}"
            )
        if len(lineage_events) != 1:
            raise AssertionError(
                f"expected one Data lineage failure notification, got {lineage_events!r}"
            )
        producer_attempts = attempts_path.read_text(encoding="utf-8").splitlines()
        if len(producer_attempts) != 2:
            raise AssertionError(
                f"expected one original and one replayed producer execution, got "
                f"{len(producer_attempts)}"
            )

        print(
            json.dumps(
                {
                    "ray_version": ray.__version__,
                    "ray_commit": ray.__commit__,
                    "loss_phase": "active_dataop_task_after_block_ref_before_metadata_ref",
                    "victim_node": victim.node_id,
                    "replacement_node": state["replacement_node"],
                    "replacement_joined": state["replacement_joined"],
                    "victim_only_object_size": state["locations"]["object_size"],
                    "lineage_task_id": state["lineage_task_id"],
                    "operator_name": state["operator_name"],
                    "lineage_failure_notifications": len(lineage_events),
                    "producer_executions": len(producer_attempts),
                    "rows": len(actual),
                    "unique_rows": len(set(actual)),
                    "exactly_once": actual == expected and len(actual) == len(set(actual)),
                    "resource_accounting": "not measured by this focused fault-injection",
                    "backpressure": "not measured by this focused fault-injection",
                },
                sort_keys=True,
            ),
            flush=True,
        )
        return 0
    finally:
        release.set()
        if controller is not None:
            controller.join(2)
        DataOpTask.on_data_ready = original_on_data_ready
        LineageTracker.register_task_failed = original_register_failed
        if ray.is_initialized():
            ray.shutdown()
        cluster.shutdown()
        try:
            attempts_path.unlink()
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
