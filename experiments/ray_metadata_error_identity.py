"""Exercise real RayTaskError identity through Ray Data metadata fetch modes.

The test compares an immutable Ray source/wheel baseline with a narrowly
pinned candidate patch. A real streaming task emits one valid block and then
fails before its next metadata item. The generator completion ref is therefore
read as metadata by DataOpTask. No node is killed and no replay success is
claimed.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pickle
from pathlib import Path
import time
from urllib.request import urlopen

BASE_COMMIT = "85a0b259cea3e7b14a1596f6c0781b0bc28154f1"
CANDIDATE_COMMIT = "088ae864edce86ef096cafb5f028bf3cfe14a3f1"
SOURCE_PATHS = {
    "physical_operator.py": "python/ray/data/_internal/execution/interfaces/physical_operator.py",
    "metadata_fetcher.py": "python/ray/data/_internal/execution/metadata_fetcher.py",
}
PINS = {
    "physical_operator.py": (
        "204257d151e532cceaae5956e9a3c68cd79990fa",
        "ddab55c7e02c82b7245296347675c3683323d12d",
    ),
    "metadata_fetcher.py": (
        "7050324502f23e1abeb9991a819ca57720315e89",
        "97593bb3f49867bfb30c2584ee9f7c5d5767a3cc",
    ),
}
VARIANT = None


def blob_sha(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def source(repo: str, commit: str, path: str, expected: str) -> bytes:
    url = f"https://raw.githubusercontent.com/{repo}/{commit}/{path}"
    with urlopen(url, timeout=30) as response:
        data = response.read(2_000_001)
    actual = blob_sha(data)
    if len(data) > 2_000_000 or actual != expected:
        raise AssertionError(f"source mismatch for {path}: expected={expected}, actual={actual}")
    return data


def prepare(variant: str) -> None:
    import ray

    if ray.__commit__ != BASE_COMMIT:
        raise AssertionError(f"expected base wheel {BASE_COMMIT}, got {ray.__commit__}")
    package = Path(importlib.util.find_spec("ray").origin).parent.parent
    for name, (base_sha, candidate_sha) in PINS.items():
        relative = SOURCE_PATHS[name]
        destination = package / relative.removeprefix("python/")
        current = destination.read_bytes()
        actual_base_sha = blob_sha(current)
        if actual_base_sha != base_sha:
            raise AssertionError(
                f"installed base wheel source mismatch: {name} path={destination} "
                f"expected={base_sha} actual={actual_base_sha} ray_commit={ray.__commit__}"
            )
        if variant == "candidate":
            candidate = source("zzchun/ray", CANDIDATE_COMMIT, relative, candidate_sha)
            destination.write_bytes(candidate)
            for pyc in destination.parent.glob(f"__pycache__/{destination.stem}.*.pyc"):
                pyc.unlink()
            print(f"candidate overlay {name}: {candidate_sha}", flush=True)
    print(
        json.dumps(
            {"ray_version": ray.__version__, "ray_commit": ray.__commit__, "variant": variant},
            sort_keys=True,
        ),
        flush=True,
    )


def run_fetcher_case(mode: str) -> dict:
    import pyarrow as pa
    import ray
    from ray.data._internal.execution.block_ref_counter import BlockRefCounter
    from ray.data._internal.execution.interfaces.physical_operator import (
        DataOpTask,
        TaskPullRequest,
    )
    from ray.data._internal.execution.metadata_fetcher import (
        InlineMetadataFetcher,
        ThreadedMetadataFetcher,
    )
    from ray.data.block import BlockAccessor, BlockMetadataWithSchema, TaskExecWorkerStats
    from ray.exceptions import RayTaskError

    @ray.remote(max_retries=0)
    def pair_then_fail():
        first = pa.table({"id": [1]})
        yield first
        accessor = BlockAccessor.for_block(first)
        metadata = accessor.get_metadata(
            task_exec_stats=TaskExecWorkerStats(task_wall_time_s=0.01)
        )
        yield pickle.dumps(
            BlockMetadataWithSchema.from_metadata(metadata, schema=accessor.schema())
        )
        yield pa.table({"id": [2]})
        raise ValueError("producer failed after yielding second block")

    generator = pair_then_fail.remote()
    emitted_rows = []
    done_events = []
    metadata_refs = []
    budget_charges = []

    def emit(bundle):
        for entry in bundle.blocks:
            block = ray.get(entry.ref)
            emitted_rows.extend(block.column("id").to_pylist())

    task = DataOpTask(
        0,
        generator,
        BlockRefCounter(),
        "producer",
        output_ready_callback=emit,
        task_done_callback=lambda error, *_: done_events.append(error),
        metadata_ready_callback=metadata_refs.append,
        object_size_ready_callback=lambda ref, size: budget_charges.append((ref.hex(), size)),
        operator_name="MapBatches(produce)",
        lineage_task_id=f"producer-lineage-{mode}",
    )

    if mode == "inline":
        fetcher = InlineMetadataFetcher()
    elif mode == "threaded":
        fetcher = ThreadedMetadataFetcher(
            get_object_locations=lambda refs: {
                ref: {"object_size": 1024} for ref in refs
            }
        )
    elif mode == "size-fallback":
        fetcher = ThreadedMetadataFetcher(get_object_locations=lambda refs: {})
    else:
        raise ValueError(mode)

    surfaced = None
    failures = []
    fetcher.start()
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            try:
                task.on_data_ready(
                    max_to_read=TaskPullRequest.inf(), metadata_fetcher=fetcher
                )
            except RayTaskError as error:
                surfaced = error
                if mode != "inline":
                    # Preserve the earlier deferred pair after the synchronous
                    # size-fallback path surfaces the later producer error.
                    fetcher.submit("producer", [task])
                    while time.monotonic() < deadline and not emitted_rows:
                        failures.extend(fetcher.emit_ready())
                        failures.extend(fetcher.fire_done_callbacks())
                        time.sleep(0.01)
                    break

            # The executor submits deferred metadata on every scheduling pass,
            # including after a synchronous fallback surfaces a later error.
            if mode != "inline":
                fetcher.submit("producer", [task])
                failures.extend(fetcher.emit_ready())
                failures.extend(fetcher.fire_done_callbacks())

            if task.has_finished or (surfaced is not None and (mode == "inline" or emitted_rows)):
                break
            time.sleep(0.01)

        if mode != "inline" and not task.has_finished and surfaced is None:
            raise TimeoutError(f"{mode}: producer task did not finish")
        if len(metadata_refs) < 2:
            raise AssertionError(f"{mode}: expected valid metadata plus terminal metadata ref")
        terminal_ref = metadata_refs[-1]
        matching_task_id = terminal_ref.task_id() == task.get_task_id()
        if not matching_task_id:
            raise AssertionError(
                f"{mode}: terminal metadata ref task ID {terminal_ref.task_id()} "
                f"does not match DataOpTask producer ID {task.get_task_id()}; "
                f"generator_ref_id={generator._generator_ref.task_id()}, "
                f"terminal_is_generator_ref={terminal_ref == generator._generator_ref}"
            )

        callback_error = done_events[0] if done_events else None
        callback_once = len(done_events) == 1
        pending_refs_cleared = (
            task.pending_block_ref.is_nil() and task.pending_meta_ref.is_nil()
        )
        result = {
            "mode": mode,
            "variant": VARIANT,
            "completion_ref_matches_producer_task": matching_task_id,
            "completion_ref_is_generator_ref": terminal_ref == generator._generator_ref,
            "emitted_row_ids": emitted_rows,
            "task_finished": task.has_finished,
            "completion_callback_count": len(done_events),
            "callback_error_type": type(callback_error).__name__ if callback_error else None,
            "surfaced_error_type": type(surfaced).__name__ if surfaced else None,
            "fetcher_failure_count": len(failures),
            "pending_refs_cleared": pending_refs_cleared,
            "budget_charge_count": len(budget_charges),
        }

        if VARIANT == "candidate":
            if emitted_rows != [1] or not task.has_finished or not callback_once:
                raise AssertionError(f"{mode}: candidate lost prior output or duplicated completion: {result}")
            if not isinstance(callback_error, RayTaskError):
                raise AssertionError(f"{mode}: callback did not receive the producer RayTaskError: {result}")
            if not pending_refs_cleared:
                raise AssertionError(f"{mode}: candidate left a pending block/metadata ref: {result}")
            if len(failures) > 1:
                raise AssertionError(f"{mode}: duplicate error accounting: {result}")
        else:
            # Baseline characterization: inline and size-fallback leave the
            # task active with refs pending; threaded reports the fetch error
            # but fires the producer callback as success.
            if emitted_rows != [1]:
                raise AssertionError(f"{mode}: baseline changed valid prior output: {result}")
            if mode == "threaded" and (
                not task.has_finished or callback_error is not None or len(failures) != 1
            ):
                raise AssertionError(f"{mode}: unexpected baseline threaded route: {result}")
            if mode != "threaded" and (
                task.has_finished or callback_once or pending_refs_cleared
            ):
                raise AssertionError(f"{mode}: unexpected baseline synchronous route: {result}")

        return result
    finally:
        fetcher.stop()


def make_control_task():
    import pyarrow as pa
    import ray
    from ray.data._internal.execution.block_ref_counter import BlockRefCounter
    from ray.data._internal.execution.interfaces.physical_operator import DataOpTask

    @ray.remote(max_retries=0)
    def idle_stream():
        yield pa.table({"id": [0]})

    return DataOpTask(
        1,
        idle_stream.remote(),
        BlockRefCounter(),
        "control",
        operator_name="MapBatches(control)",
        lineage_task_id="control-lineage",
    )


def run_identity_controls() -> dict:
    import ray
    from ray.data._internal.execution.interfaces.physical_operator import (
        is_data_lineage_recoverable_error,
    )
    from ray.exceptions import ObjectLostError, RayActorError, RayTaskError

    @ray.remote
    def foreign_failure():
        raise ValueError("foreign producer failure")

    foreign_ref = foreign_failure.remote()
    foreign_error = None
    try:
        ray.get(foreign_ref)
    except RayTaskError as error:
        foreign_error = error
    if foreign_error is None:
        raise AssertionError("foreign producer unexpectedly succeeded")

    foreign_task = make_control_task()
    foreign_task._pending_block_ref = ray.put(b"pending")
    foreign_task._pending_meta_ref = foreign_ref
    if foreign_task.get_task_id() == foreign_ref.task_id():
        raise AssertionError("foreign control did not create distinct producer task IDs")
    foreign_accepted = foreign_task.drain_on_metadata_task_error(foreign_ref, foreign_error)
    if foreign_accepted or foreign_task.pending_meta_ref != foreign_ref:
        raise AssertionError("foreign producer error was incorrectly attributed to this task")

    recoverable_results = {}
    for name, cause in (
        ("ObjectLostError", ObjectLostError("0" * 40, None, "")),
        ("RayActorError", RayActorError(actor_id="1" * 40, error_msg="actor died")),
    ):
        error = RayTaskError("producer", "synthetic remote traceback", cause).as_instanceof_cause()
        if not isinstance(error, RayTaskError) or not is_data_lineage_recoverable_error(error):
            raise AssertionError(f"{name} did not retain recoverable RayTaskError identity")
        task = make_control_task()
        ref = task.get_waitable()._generator_ref
        task._pending_block_ref = ray.put(b"pending")
        task._pending_meta_ref = ref
        accepted = task.drain_on_metadata_task_error(ref, error)
        if accepted or task.pending_meta_ref != ref or task.pending_block_ref.is_nil():
            raise AssertionError(f"{name} was incorrectly drained as an ordinary producer error")
        recoverable_results[name] = {
            "recoverable": True,
            "accepted_as_terminal_producer_failure": accepted,
            "pending_refs_preserved": True,
        }

    generic = RayTaskError(
        "producer", "synthetic remote traceback", ValueError("ordinary producer error")
    ).as_instanceof_cause()
    task = make_control_task()
    ref = task.get_waitable()._generator_ref
    task._pending_block_ref = ray.put(b"pending")
    task._pending_meta_ref = ref
    accepted = task.drain_on_metadata_task_error(ref, generic)
    if not accepted or not task.pending_meta_ref.is_nil() or not task.pending_block_ref.is_nil():
        raise AssertionError("ordinary matching producer failure was not drained")
    return {
        "foreign_task_id_rejected": not foreign_accepted,
        "recoverable_controls": recoverable_results,
        "generic_matching_producer_error_accepted": accepted,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", choices=("base", "candidate"), required=True)
    args = parser.parse_args()
    global VARIANT
    VARIANT = args.variant
    prepare(VARIANT)

    import ray
    ray.init(num_cpus=3, include_dashboard=False, log_to_driver=False)
    try:
        results = [run_fetcher_case(mode) for mode in ("inline", "threaded", "size-fallback")]
        controls = run_identity_controls() if VARIANT == "candidate" else {"skipped": "candidate-only method"}
        report = {
            "base_commit": BASE_COMMIT,
            "candidate_commit": CANDIDATE_COMMIT,
            "variant": VARIANT,
            "fetcher_cases": results,
            "identity_controls": controls,
            "limitations": [
                "No physical worker/node loss is injected.",
                "No Data executor lineage reconstruction or successful replay is claimed.",
                "The experiment tests task-error identity and metadata-fetcher routing only.",
                "No Ray upstream repository is modified.",
            ],
        }
        print(json.dumps(report, indent=2, sort_keys=True), flush=True)
    finally:
        ray.shutdown()


if __name__ == "__main__":
    main()
