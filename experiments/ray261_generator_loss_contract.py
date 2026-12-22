"""Deterministic Ray 2.61.0 contract for generator task errors after a block ref.

Uses the real ObjectRefGenerator._next_sync and DataOpTask.on_data_ready with
a fake Core stream and ordinary local ObjectRefs. It does not kill a node or
claim successful Data lineage reconstruction.
"""
from __future__ import annotations

import json
from unittest.mock import patch

import ray
from ray._private.object_ref_generator import ObjectRefGenerator
from ray.data._internal.execution.block_ref_counter import BlockRefCounter
from ray.data._internal.execution.interfaces.physical_operator import DataOpTask
from ray.data._internal.execution.metadata_fetcher import InlineMetadataFetcher
from ray.exceptions import ObjectLostError, ObjectRefStreamEndOfStreamError

EXPECTED_VERSION = "2.61.0"
EXPECTED_COMMIT = "57eb4449db0fd947ffd304817e4e063bcf7adeb3"


class FakeCoreWorker:
    def __init__(self, block_ref, generator_ref):
        self._block_ref = block_ref
        self._generator_ref = generator_ref
        self._read = False

    def peek_object_ref_stream(self, generator_ref):
        expected = self._block_ref if not self._read else self._generator_ref
        return expected, True

    def try_read_next_object_ref_stream(self, generator_ref):
        if not self._read:
            self._read = True
            return self._block_ref
        raise ObjectRefStreamEndOfStreamError()

    def is_object_ref_stream_finished(self, generator_ref):
        return self._read

    def async_delete_object_ref_stream(self, generator_ref):
        return None


class FakeWorker:
    def __init__(self, core_worker):
        self.core_worker = core_worker

    def check_connected(self):
        return None


class StopBeforeMetadata:
    def __init__(self, block_ref):
        self._block_ref = block_ref
        self._calls = 0

    def _stream_exhausted(self):
        return False

    def _next_sync(self, timeout_s=None):
        self._calls += 1
        if self._calls == 1:
            return self._block_ref
        raise StopIteration


def run_terminal_generator_error_case():
    block_ref = ray.put(b"producer block")
    generator_ref = ray.put("terminal task error")
    generator = ObjectRefGenerator(
        generator_ref, FakeWorker(FakeCoreWorker(block_ref, generator_ref))
    )
    task = DataOpTask(
        0, generator, BlockRefCounter(), "producer",
        operator_name="MapBatches(produce)", lineage_task_id="producer:0",
    )
    original_get = ray.get
    generator_error_reads = []

    def fake_get(ref, *args, **kwargs):
        if ref == generator_ref:
            generator_error_reads.append(ref.hex())
            raise RuntimeError("simulated worker/system failure")
        return original_get(ref, *args, **kwargs)

    try:
        with patch("ray.get", side_effect=fake_get):
            task.on_data_ready(None, InlineMetadataFetcher())
    except RuntimeError as exc:
        surfaced = type(exc).__name__
        message = str(exc)
    else:
        raise AssertionError("terminal generator failure was not surfaced")

    if not task.is_lineage_tracked:
        raise AssertionError("fixture task must be lineage tracked")
    if task._pending_block_ref != block_ref:
        raise AssertionError("the already-yielded block ref should remain pending")
    if task._pending_meta_ref != generator_ref:
        raise AssertionError("terminal generator ref was not consumed as metadata")
    if task._task_error is not None:
        raise AssertionError("generic metadata error escaped before task completion")
    if len(generator_error_reads) != 2:
        raise AssertionError(
            f"expected generator completion ref to be read twice, got {len(generator_error_reads)}"
        )

    return {
        "stream_next_result": "terminal_generator_ref",
        "metadata_fetch_exception": surfaced,
        "pending_block_ref_retained": True,
        "pending_metadata_ref_is_generator_completion_ref": True,
        "generator_completion_ref_reads": len(generator_error_reads),
        "lineage_task_tracked": True,
        "lineage_replay_entry": "not reached by DataOpTask",
        "exception_message": message,
    }


def run_object_lost_control_case():
    block_ref = ray.put(b"lost producer block")
    task = DataOpTask(
        1, StopBeforeMetadata(block_ref), BlockRefCounter(), "producer",
        operator_name="MapBatches(produce)", lineage_task_id="producer:1",
    )

    def fake_get(ref, *args, **kwargs):
        if ref == block_ref:
            raise ObjectLostError("simulated lost block ref")
        raise AssertionError(f"unexpected ray.get for {ref!r}")

    try:
        with patch("ray.get", side_effect=fake_get):
            task.on_data_ready(None, InlineMetadataFetcher())
    except ObjectLostError:
        return {
            "stream_next_result": "StopIteration",
            "pending_block_read": "ObjectLostError",
            "lineage_task_tracked": task.is_lineage_tracked,
            "lineage_replay_entry": "executor can receive ObjectLostError",
        }
    raise AssertionError("StopIteration control did not propagate ObjectLostError")


def main():
    if ray.__version__ != EXPECTED_VERSION or ray.__commit__ != EXPECTED_COMMIT:
        raise SystemExit(
            f"expected Ray {EXPECTED_VERSION} {EXPECTED_COMMIT}, "
            f"got {ray.__version__} {getattr(ray, '__commit__', None)}"
        )
    ray.init(num_cpus=1, include_dashboard=False, log_to_driver=False)
    try:
        report = {
            "ray_version": ray.__version__,
            "ray_commit": ray.__commit__,
            "terminal_generator_error_case": run_terminal_generator_error_case(),
            "object_lost_control_case": run_object_lost_control_case(),
            "conclusion": (
                "The terminal generator completion ref is consumed as metadata and surfaces "
                "a generic task error; the StopIteration/ObjectLostError control reaches the "
                "lineage-capable exception path."
            ),
            "limitations": [
                "Deterministic fake Core stream; no physical worker or node loss.",
                "Demonstrates DataOpTask exception routing, not successful Data lineage replay.",
                "No upstream source was modified.",
            ],
        }
        print(json.dumps(report, indent=2, sort_keys=True), flush=True)
    finally:
        ray.shutdown()


if __name__ == "__main__":
    main()
