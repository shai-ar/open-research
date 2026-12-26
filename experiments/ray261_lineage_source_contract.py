"""Check the pinned Ray 2.61.0 Data-lineage recovery control-flow contract.

This is a non-destructive source inspection. It does not execute Ray or claim
that physical worker loss was recovered.
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
import subprocess

EXPECTED_COMMIT = "57eb4449db0fd947ffd304817e4e063bcf7adeb3"
EXPECTED_BLOBS = {
    "python/ray/data/_internal/execution/interfaces/physical_operator.py":
        "449953eaea982d5995c01b89b6bde03d4063741a",
    "python/ray/data/_internal/execution/streaming_executor_state.py":
        "3e034dae3ea1aa83a523d9b3cc33a906136b0fd9",
    "python/ray/data/_internal/execution/lineage_tracker.py":
        "2821716766879625672e50be47869ce09e14f60c",
}


def git(source: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(source), *args], text=True, stderr=subprocess.STDOUT
    ).strip()


def function_source(tree: ast.AST, source: str, name: str) -> str:
    matches = [
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == name
    ]
    if len(matches) != 1:
        raise AssertionError(f"expected exactly one {name} definition, found {len(matches)}")
    segment = ast.get_source_segment(source, matches[0])
    if segment is None:
        raise AssertionError(f"could not extract {name}")
    return segment


def verify_source_contract(sources: dict[str, str]) -> dict[str, bool]:
    """Assert routing, plan registration, and one-time resource-release ordering."""
    physical = sources["physical_operator"]
    executor = sources["streaming_executor_state"]
    tracker = sources["lineage_tracker"]
    physical_tree = ast.parse(physical)
    executor_tree = ast.parse(executor)
    tracker_tree = ast.parse(tracker)

    # A tracked task is the only task eligible for lineage replay.
    reconstruct = function_source(executor_tree, executor, "_reconstruct_lost_object")
    assert "not isinstance(task, DataOpTask) or not task.is_lineage_tracked" in reconstruct
    assert "lineage_tracker.register_task_failed(" in reconstruct
    assert "task.mark_aborted(lost_error, aborted_for_reconstruction=True)" in reconstruct
    assert reconstruct.index("lineage_tracker.register_task_failed(") < reconstruct.index(
        "task.mark_aborted(lost_error, aborted_for_reconstruction=True)"
    )

    # Only ObjectLostError enters the reconstruction path; missing tracker and
    # failed reconstruction retain explicit terminal/error accounting.
    process = function_source(executor_tree, executor, "process_completed_tasks")
    assert "except ObjectLostError as e:" in process
    assert "if lineage_tracker is None:" in process
    assert "_record_errored_block(e, state.op.name)" in process
    assert "lineage_tracker.num_object_reconstruction_attempts += 1" in process
    assert "_reconstruct_lost_object(" in process
    assert "task.mark_aborted(recon_error)" in process

    # mark_aborted is idempotent: a finished task returns before the callback.
    mark = function_source(physical_tree, physical, "mark_aborted")
    finished_guard = "if self._state is TaskGeneratorState.FINISHED:"
    callback = "self._task_done_callback("
    assert finished_guard in mark and callback in mark
    assert mark.index(finished_guard) < mark.index(callback)
    assert "assert not aborted_for_reconstruction or self.is_lineage_tracked" in mark
    assert mark.index(callback) < mark.index("self._state = TaskGeneratorState.FINISHED")

    # The tracker rejects unknown tasks, closes the failed attempt, and returns
    # a deterministic de-duplicated seed set.
    register = function_source(tracker_tree, tracker, "register_task_failed")
    assert "if task_node is None:" in register
    assert "self._finish_attempt(task_node)" in register
    assert "seed_task_ids: Set[LineageTaskId] = set()" in register
    assert "return sorted(seed_task_ids), reconstruction_plan_id_to_attach" in register
    return {
        "tracked_task_guard": True,
        "failure_plan_before_abort": True,
        "object_lost_only_routing": True,
        "missing_tracker_error_accounting": True,
        "finished_task_callback_idempotency": True,
        "reconstruction_abort_resource_release": True,
        "registered_seed_validation_and_deterministic_order": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    args = parser.parse_args()
    source = args.source_dir.resolve()
    commit = git(source, "rev-parse", "HEAD")
    if commit != EXPECTED_COMMIT:
        raise SystemExit(f"Ray source commit mismatch: {commit}")
    for path, expected in EXPECTED_BLOBS.items():
        actual = git(source, "rev-parse", f"HEAD:{path}")
        if actual != expected:
            raise SystemExit(f"Ray source blob mismatch for {path}: {actual}")
    root = source / "python/ray/data/_internal/execution"
    sources = {
        "physical_operator": (root / "interfaces/physical_operator.py").read_text(),
        "streaming_executor_state": (root / "streaming_executor_state.py").read_text(),
        "lineage_tracker": (root / "lineage_tracker.py").read_text(),
    }
    checks = verify_source_contract(sources)
    print(json.dumps({
        "ray_commit": commit,
        "source_blobs": EXPECTED_BLOBS,
        "checks": checks,
        "scope": "static source contract; no physical-loss or runtime replay claim",
    }, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
