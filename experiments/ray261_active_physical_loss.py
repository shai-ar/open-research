"""Inject physical worker loss while Ray Data consumes a tracked task output.

Pinned to the Ray 2.61.0 CPU release. The driver gates the payload-producing
DataOpTask after its block ref is pulled but before its metadata ref is consumed,
proves victim-only Plasma placement, removes that node on the main thread, and
adds a replacement before the executor resumes. A downstream map stage must
read the lost block so the active Data executor can observe and reconstruct it.
This is separate from loss after Dataset.materialize() has completed.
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
REPLACEMENT_TIMEOUT_S = 30


def produce(batch):
    with open(os.environ["RAY_ACTIVE_LOSS_ATTEMPTS"], "a", encoding="utf-8") as f:
        f.write("attempt\n")
        f.flush()
        os.fsync(f.fileno())
    return {
        "id": batch["id"],
        "payload": ["x" * PAYLOAD_BYTES for _ in range(len(batch["id"]))],
    }


def consume(batch):
    if any(len(payload) != PAYLOAD_BYTES for payload in batch["payload"]):
        raise AssertionError("consumer did not read the complete producer payload")
    return {"id": batch["id"]}


def main() -> int:
    if ray.__version__ != EXPECTED_VERSION or ray.__commit__ != EXPECTED_COMMIT:
        raise SystemExit(
            f"expected Ray {EXPECTED_VERSION} {EXPECTED_COMMIT}, "
            f"got {ray.__version__} {ray.__commit__}"
        )

    attempts_fd, attempts_name = tempfile.mkstemp(prefix="ray-active-loss-", suffix=".txt")
    os.close(attempts_fd)
    attempts_path = Path(attempts_name)
    os.environ["RAY_ACTIVE_LOSS_ATTEMPTS"] = str(attempts_path)

    state = {"used": False}
    gate_ready = threading.Event()
    release_gate = threading.Event()
    consumer_rows = []
    consumer_errors = []
    lineage_events = []
    original_on_data_ready = DataOpTask.on_data_ready
    original_register_failed = LineageTracker.register_task_failed
    cluster = Cluster()
    victim = None

    def record_failed(self, lineage_task_id, reconstruction_plan_id=None):
        lineage_events.append(
            {"lineage_task_id": lineage_task_id, "plan_id": reconstruction_plan_id}
        )
        return original_register_failed(self, lineage_task_id, reconstruction_plan_id)

    def gated_on_data_ready(self, max_bytes_to_read, metadata_fetcher):
        # ReadRange is also a tracked DataOpTask. Gate only the producer map
        # output, after its object has been proven large and victim-local.
        if (
            not state["used"]
            and self.is_lineage_tracked
            and "MapBatches(produce)" in self.operator_name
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

                if "MapBatches(consume)" in self.operator_name:
                    raise AssertionError(
                        "producer and consumer are still fused; the loss gate must observe "
                        "a producer-only physical operator"
                    )
                state.update(
                    used=True,
                    task=self,
                    block_ref=ref,
                    lineage_task_id=self.lineage_task_id,
                    operator_name=self.operator_name,
                    task_was_active=not self.is_drained(),
                    locations=location,
                )
                if not state["task_was_active"]:
                    raise AssertionError("captured DataOpTask was already drained")

                # Ray invokes on_data_ready from its streaming-executor thread,
                # not the Python main thread. Cluster node lifecycle operations
                # install signal handlers, so hand the gate to the main thread.
                gate_ready.set()
                if not release_gate.wait(timeout=REPLACEMENT_TIMEOUT_S):
                    raise TimeoutError("main thread did not complete the physical-loss gate")

            self._block_ready_callback = block_ready
            try:
                return original_on_data_ready(self, max_bytes_to_read, metadata_fetcher)
            finally:
                self._block_ready_callback = original_callback

        return original_on_data_ready(self, max_bytes_to_read, metadata_fetcher)

    try:
        memory = 256 * 1024 * 1024
        cluster.add_node(
            num_cpus=0,
            object_store_memory=memory,
            include_dashboard=False,
        )
        # Connect the driver to the head before creating the dedicated victim.
        # This makes the producer's only eligible resource node unambiguously
        # removable without disconnecting the driver.
        ray.init(
            address=cluster.address,
            log_to_driver=False,
            job_config=JobConfig(_disable_job_level_lineage_reconstruction=True),
        )
        victim = cluster.add_node(
            num_cpus=2,
            object_store_memory=memory,
            resources={"lineage_probe": 1},
            include_dashboard=False,
        )
        driver_node = ray._private.worker.global_worker.node
        if victim._raylet_socket_name == driver_node._raylet_socket_name:
            raise AssertionError("producer victim is the driver-connected Ray node")
        print(
            json.dumps(
                {
                    "head_node": cluster.head_node.node_id,
                    "driver_node": driver_node.node_id,
                    "victim_node": victim.node_id,
                    "victim_is_driver": False,
                },
                sort_keys=True,
            ),
            flush=True,
        )
        from ray.data import DataContext

        if not DataContext.get_current().enable_ray_data_reconstruction:
            raise AssertionError("Ray Data job-level reconstruction is not enabled")
        DataContext.get_current().max_errored_blocks = 0

        # Keep the experiment within Ray Data's supported reconstruction subset:
        # only source + map operators are supported. A shuffle barrier prevents
        # fusion but also disables Data lineage reconstruction, so remove the
        # physical FuseOperators rule in this one-shot, isolated probe process.
        # This is an experiment control, not a production recommendation.
        from ray.data._internal.logical.optimizers import get_physical_ruleset

        physical_ruleset = get_physical_ruleset()
        fusion_rules = [
            rule for rule in list(physical_ruleset)
            if rule.__name__ == "FuseOperators"
        ]
        if len(fusion_rules) != 1:
            raise AssertionError(
                f"expected exactly one physical FuseOperators rule, got "
                f"{[rule.__module__ + '.' + rule.__name__ for rule in fusion_rules]!r}"
            )
        physical_ruleset.remove(fusion_rules[0])
        print(
            json.dumps(
                {
                    "physical_fusion_disabled": True,
                    "removed_rule": fusion_rules[0].__module__ + "." + fusion_rules[0].__name__,
                    "reason": "preserve map-only plan for Ray Data lineage reconstruction",
                },
                sort_keys=True,
            ),
            flush=True,
        )

        DataOpTask.on_data_ready = gated_on_data_ready
        LineageTracker.register_task_failed = record_failed

        dataset = (
            ray.data.range(ROWS, override_num_blocks=1)
            .map_batches(
                produce,
                batch_size=ROWS,
                resources={"lineage_probe": 1},
                max_retries=0,
            )
            .map_batches(
                consume,
                batch_size=ROWS,
                resources={"lineage_probe": 1},
                max_retries=0,
            )
        )
        def consume_dataset():
            try:
                consumer_rows.extend(dataset.take_all())
            except BaseException as exc:
                consumer_errors.append(exc)

        consumer = threading.Thread(
            target=consume_dataset,
            name="ray-data-active-loss-consumer",
            daemon=True,
        )
        consumer.start()
        try:
            if not gate_ready.wait(timeout=REPLACEMENT_TIMEOUT_S):
                if consumer_errors:
                    raise consumer_errors[0]
                raise TimeoutError("producer output placement gate was not reached")

            # This block runs on the Python main thread, which is required by
            # Ray Cluster's signal-handler registration during node lifecycle.
            cluster.remove_node(victim, allow_graceful=False)
            replacement = cluster.add_node(
                num_cpus=2,
                object_store_memory=256 * 1024 * 1024,
                resources={"lineage_probe": 1},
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
        finally:
            release_gate.set()

        consumer.join(timeout=REPLACEMENT_TIMEOUT_S)
        if consumer.is_alive():
            raise TimeoutError("Ray Data consumer thread did not finish")
        if consumer_errors:
            raise consumer_errors[0]
        rows = consumer_rows
        if not state["used"] or not state.get("replacement_joined"):
            raise AssertionError(f"active physical-loss gate did not complete: {state!r}")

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
                    "loss_phase": "active_map_task_after_block_ref_before_metadata_ref",
                    "operator": state["operator_name"],
                    "victim_node": victim.node_id,
                    "replacement_node": state["replacement_node"],
                    "replacement_joined": state["replacement_joined"],
                    "victim_only_object_size": state["locations"]["object_size"],
                    "lineage_task_id": state["lineage_task_id"],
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
