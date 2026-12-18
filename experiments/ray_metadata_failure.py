"""CPU regression of deferred metadata failure routing in Ray #68903."""
from __future__ import annotations

import argparse
import ast
from collections import deque
from enum import Enum
import hashlib
from pathlib import Path
from threading import Lock
from types import SimpleNamespace
import unittest
from urllib.request import urlopen

ROOT = "python/ray/data/_internal/execution/"
BASE = ("ray-project/ray", "85a0b259cea3e7b14a1596f6c0781b0bc28154f1")
PATCH = ("zzchun/ray", "e2ef133729ff5a3c6979776b2c2646e9c882e89a")
PINS = {
    "1-base-physical_operator.py": (*BASE, ROOT + "interfaces/physical_operator.py", "204257d151e532cceaae5956e9a3c68cd79990fa"),
    "1-candidate-physical_operator.py": (*PATCH, ROOT + "interfaces/physical_operator.py", "f3d8ca9f1b4d84b16635817b40d9fb544b4698b6"),
    "1-base-metadata_fetcher.py": (*BASE, ROOT + "metadata_fetcher.py", "7050324502f23e1abeb9991a819ca57720315e89"),
    "1-candidate-metadata_fetcher.py": (*PATCH, ROOT + "metadata_fetcher.py", "97593bb3f49867bfb30c2584ee9f7c5d5767a3cc"),
}
SOURCE_DIR = None


def source(name):
    repo, rev, path, expected = PINS[name]
    if SOURCE_DIR is None:
        with urlopen(f"https://raw.githubusercontent.com/{repo}/{rev}/{path}", timeout=20) as response:
            data = response.read(2_000_001)
    else:
        data = (SOURCE_DIR / name).read_bytes()
    actual = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if len(data) > 2_000_000 or actual != expected:
        raise ValueError(f"{name}: source size or blob mismatch")
    return ast.parse(data)


def extract(tree, cls_name, methods, env):
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls_name)
    nodes = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in methods]
    if len(nodes) != len(methods):
        raise ValueError("unexpected upstream method set")
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[future, *nodes], type_ignores=[])),
                 "<verified upstream AST>", "exec"), env)
    return {name: env[name] for name in methods}


class RayTaskError(Exception):
    pass


class Ref:
    def __init__(self, owner):
        self.owner = owner

    def task_id(self):
        return self.owner

    @staticmethod
    def nil():
        return None


class TaskGeneratorState(Enum):
    DRAINED = 1
    FINISHED = 2


class Task:
    def __init__(self, owner, ref_owner, lineage, events):
        self._state = TaskGeneratorState.DRAINED
        self._task_error = None
        self._last_block_meta = None
        self._total_output_backpressure_s = 0
        self._pending_meta_ref = Ref(ref_owner)
        self._pending_block_ref = Ref(ref_owner)
        self.owner = owner
        self.is_lineage_tracked = lineage
        self.pending = 1
        self._task_done_callback = lambda error, *args: events.append(error)

    @property
    def task_error(self):
        return self._task_error

    @property
    def has_finished(self):
        return self._state is TaskGeneratorState.FINISHED

    def has_pending_emits(self):
        return bool(self.pending)

    def get_task_id(self):
        return self.owner

    def mark_emitted(self):
        self.pending -= 1


class MetadataContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.variants = {}
        for variant in ("base", "candidate"):
            physical = source(f"1-{variant}-physical_operator.py")
            metadata = source(f"1-{variant}-metadata_fetcher.py")
            methods = ["mark_done"]
            if variant == "candidate":
                methods.append("drain_on_metadata_task_error")
            t_methods = extract(physical, "DataOpTask", methods, {
                "TaskGeneratorState": TaskGeneratorState, "TaskExecDriverStats": SimpleNamespace,
                "RayTaskError": RayTaskError, "ray": SimpleNamespace(ObjectRef=Ref),
                "is_data_lineage_recoverable_error": lambda error: getattr(error, "recoverable", False),
            })
            f_methods = extract(metadata, "ThreadedMetadataFetcher", ["emit_ready", "fire_done_callbacks"],
                                {"_Signal": SimpleNamespace(NOT_READY=object())})
            cls.variants[variant] = (type("ObservedTask", (Task,), t_methods),
                                     type("ObservedFetcher", (), f_methods))

    def observe(self, variant, error, *, ref_owner="producer", lineage=False):
        task_type, fetcher_type = self.variants[variant]
        events = []
        task = task_type("producer", ref_owner, lineage, events)
        fetcher = fetcher_type()
        fetcher._thread_failure_lock = Lock()
        fetcher._thread_failure = None
        fetcher._fifos = {"operator": deque([SimpleNamespace(
            task=task, meta_ref=task._pending_meta_ref, block_ref=task._pending_block_ref)])}
        fetcher._drained_tasks = {task}
        fetcher._pop_result = lambda ref: error
        routed = fetcher.emit_ready()
        completed = fetcher.fire_done_callbacks()
        # The real methods must not produce another callback on replay.
        self.assertEqual(fetcher.emit_ready(), [])
        self.assertEqual(fetcher.fire_done_callbacks(), [])
        self.assertEqual(task.pending, 0)
        self.assertTrue(task.has_finished)
        return [v for _, v in routed], [v for _, v in completed], events, task

    def test_own_producer_failure_and_callback(self):
        error = RayTaskError("serialization failed")
        routed, completed, events, _ = self.observe("base", error)
        self.assertEqual((routed, completed, events), ([error], [], [None]))
        routed, completed, events, task = self.observe("candidate", error)
        self.assertEqual((routed, completed, events), ([], [error], [error]))
        self.assertIsNone(task._pending_meta_ref)
        self.assertIsNone(task._pending_block_ref)

    def test_foreign_producer_is_not_reclassified(self):
        error = RayTaskError("different task")
        routed, completed, events, task = self.observe("candidate", error, ref_owner="other")
        self.assertEqual((routed, completed, events), ([error], [], [None]))
        self.assertIsNotNone(task._pending_meta_ref)

    def test_recoverable_lineage_failure_is_not_reclassified(self):
        error = RayTaskError("recoverable")
        error.recoverable = True
        routed, completed, events, _ = self.observe("candidate", error, lineage=True)
        self.assertEqual((routed, completed, events), ([error], [], [None]))

    def test_non_producer_exception_remains_block_failure(self):
        error = ValueError("other failure")
        routed, completed, events, _ = self.observe("candidate", error)
        self.assertEqual((routed, completed, events), ([error], [], [None]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
