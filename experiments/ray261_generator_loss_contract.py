"""Deterministic Ray 2.61.0 contract for generator task errors after a block ref.

Uses the real ObjectRefGenerator._next_sync and DataOpTask.on_data_ready with
a fake Core stream and ordinary local ObjectRefs. It does not kill a node or
claim successful Data lineage reconstruction.
"""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import patch

import ray
from ray._private.object_ref_generator import ObjectRefGenerator
from ray.data._internal.execution.block_ref_counter import BlockRefCounter
from ray.data._internal.execution.interfaces.physical_operator import DataOpTask
from ray.data._internal.execution.metadata_fetcher import InlineMetadataFetcher
from ray.data._internal.execution import streaming_executor_state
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
            raise ObjectLostError(block_ref.hex(), None, "")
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



class FakePhysicalOperator:
    """Small executor-facing operator shell for process_completed_tasks."""

    name = "MapBatches(produce)"

    def __init__(self, task):
        self._task = task

    def get_active_tasks(self):
        return [self._task]

    def notify_in_task_output_backpressure(self, in_backpressure, policy):
        return None

    def has_next(self):
        return False


class FakeOpState:
    def __init__(self, op):
        self.op = op


def run_executor_routing_case():
    """Drive both DataOpTask outcomes through the real executor dispatcher.

    The reconstruction function is spied rather than executed: this test proves
    whether the exception reaches the Data-owned replay entry point, not whether
    a complete lineage plan can be rebuilt.
    """
    replay_calls = []

    # A terminal generator-task error after a yielded block is surfaced as a
    # generic metadata-fetch exception. The executor must count it as an error,
    # not misclassify it as an ObjectLostError replay request.
    block_ref = ray.put(b"terminal-error block")
    generator_ref = ray.put("terminal task error")
    generator = ObjectRefGenerator(
        generator_ref, FakeWorker(FakeCoreWorker(block_ref, generator_ref))
    )
    terminal_task = DataOpTask(
        2, generator, BlockRefCounter(), "producer",
        operator_name="MapBatches(produce)", lineage_task_id="producer:2",
    )
    terminal_op = FakePhysicalOperator(terminal_task)
    terminal_state = FakeOpState(terminal_op)
    terminal_tracker = SimpleNamespace(num_object_reconstruction_attempts=0)

    terminal_block_probe_reads = []

    def terminal_get(ref, *args, **kwargs):
        if ref == generator_ref:
            raise RuntimeError("simulated terminal producer failure")
        if ref == block_ref:
            # Model the important joint-failure case: the generator completion
            # ref reports a producer/system failure while the already-yielded
            # block is independently unavailable. Current DataOpTask does not
            # inspect this ref when metadata fetch fails.
            terminal_block_probe_reads.append(ref.hex())
            raise ObjectLostError(ref.hex(), None, "")
        return original_get(ref, *args, **kwargs)

    original_get = ray.get
    with (
        patch("ray.wait", return_value=([generator], [])),
        patch("ray.get", side_effect=terminal_get),
        patch.object(
            streaming_executor_state,
            "_reconstruct_lost_object",
            side_effect=lambda *args: replay_calls.append(args),
        ),
    ):
        terminal_errors = streaming_executor_state.process_completed_tasks(
            {terminal_op: terminal_state},
            [],
            -1,
            SimpleNamespace(should_unblock=lambda op: False,
                           notify_release_emitted=lambda op: None),
            InlineMetadataFetcher(),
            terminal_tracker,
        )

    if terminal_errors != 1:
        raise AssertionError(
            f"terminal generator error should be counted once, got {terminal_errors}"
        )
    if replay_calls or terminal_tracker.num_object_reconstruction_attempts != 0:
        raise AssertionError("generic terminal task error incorrectly entered lineage replay")
    if terminal_block_probe_reads:
        raise AssertionError(
            "baseline must expose that DataOpTask never probes the pending block "
            "after terminal metadata-fetch failure"
        )

    # Control: a tracked task whose pending block itself raises ObjectLostError
    # must enter the executor's dedicated reconstruction handler exactly once.
    lost_block_ref = ray.put(b"lost producer block")
    lost_generator = StopBeforeMetadata(lost_block_ref)
    lost_task = DataOpTask(
        3, lost_generator, BlockRefCounter(), "producer",
        operator_name="MapBatches(produce)", lineage_task_id="producer:3",
    )
    lost_op = FakePhysicalOperator(lost_task)
    lost_state = FakeOpState(lost_op)
    lost_tracker = SimpleNamespace(num_object_reconstruction_attempts=0)

    def lost_get(ref, *args, **kwargs):
        if ref == lost_block_ref:
            raise ObjectLostError(lost_block_ref.hex(), None, "")
        raise AssertionError(f"unexpected ray.get for {ref!r}")

    with (
        patch("ray.wait", return_value=([lost_generator], [])),
        patch("ray.get", side_effect=lost_get),
        patch.object(
            streaming_executor_state,
            "_reconstruct_lost_object",
            side_effect=lambda *args: replay_calls.append(args),
        ),
    ):
        lost_errors = streaming_executor_state.process_completed_tasks(
            {lost_op: lost_state},
            [],
            -1,
            SimpleNamespace(should_unblock=lambda op: False,
                           notify_release_emitted=lambda op: None),
            InlineMetadataFetcher(),
            lost_tracker,
        )

    if lost_errors != 0:
        raise AssertionError(f"ObjectLostError replay control counted as an error: {lost_errors}")
    if len(replay_calls) != 1 or replay_calls[0][3] is not lost_task:
        raise AssertionError("ObjectLostError did not reach the executor replay handler once")
    if lost_tracker.num_object_reconstruction_attempts != 1:
        raise AssertionError("executor did not increment the reconstruction-attempt counter")

    return {
        "terminal_generator_error": {
            "executor_errors": terminal_errors,
            "lineage_replay_calls": 0,
            "reconstruction_attempts": terminal_tracker.num_object_reconstruction_attempts,
            "pending_block_probe_reads": len(terminal_block_probe_reads),
            "pending_block_fault_injected": "ObjectLostError",
        },
        "pending_block_object_lost_control": {
            "executor_errors": lost_errors,
            "lineage_replay_calls": len(replay_calls),
            "reconstruction_attempts": lost_tracker.num_object_reconstruction_attempts,
            "replay_handler_received_originating_task": True,
        },
        "conclusion": (
            "The real dispatcher routes a terminal generator error as an ordinary task "
            "error even when the pending block is independently unavailable; it does "
            "route ObjectLostError when that exception is directly raised by the block "
            "read. This isolates the missing classification edge."
        ),
    }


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
            "executor_routing_case": run_executor_routing_case(),
            "conclusion": (
                "A terminal generator error masks an independently injected pending-block "
                "ObjectLostError because DataOpTask does not probe that block; a direct "
                "pending-block ObjectLostError reaches the executor lineage handler."
            ),
            "limitations": [
                "Deterministic fake Core stream; no physical worker or node loss.",
                "Exercises real process_completed_tasks exception routing with the reconstruction handler spied, not executed.",
                "No upstream source was modified.",
            ],
        }
        print(json.dumps(report, indent=2, sort_keys=True), flush=True)
    finally:
        ray.shutdown()


if __name__ == "__main__":
    main()
