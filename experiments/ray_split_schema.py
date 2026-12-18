"""Reproduce the coordinator schema-cache lifetime in Ray #68978 at source boundary."""
from __future__ import annotations

import argparse
import ast
import hashlib
from pathlib import Path
from threading import Lock
from types import SimpleNamespace
import unittest
from urllib.request import urlopen

REVISION = "688f4e33254fe34001347b2923cee7edfff6ea5c"
ROOT = "python/ray/data/_internal/iterator/"
PINS = {
    "5-base-stream_split_iterator.py": ("stream_split_iterator.py", "8c251e46c1bb9b858c62673e947cb9bea476b91d", "SplitCoordinator"),
    "5-base-push_split_coordinator.py": ("push_split_coordinator.py", "86bdabad9239de4dda7a4b6bb64df1f21bf04ac8", "PushSplitCoordinator"),
}
SOURCE_DIR = None


def load(name):
    path, expected, cls_name = PINS[name]
    if SOURCE_DIR is None:
        with urlopen(f"https://raw.githubusercontent.com/ray-project/ray/{REVISION}/{ROOT}{path}", timeout=20) as response:
            data = response.read(2_000_001)
    else:
        data = (SOURCE_DIR / name).read_bytes()
    actual = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if len(data) > 2_000_000 or actual != expected:
        raise ValueError(f"{name}: source size or blob mismatch")
    tree = ast.parse(data)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls_name)
    methods = [n for n in cls.body if isinstance(n, ast.FunctionDef)
               and n.name in {"get_dataset_schema", "_reset_state"}]
    if len(methods) != 2:
        raise ValueError("unexpected upstream coordinator method set")
    env = {"_SplitFlow": SimpleNamespace}
    exec(compile(ast.fix_missing_locations(ast.Module(body=methods, type_ignores=[])),
                 "<verified upstream AST>", "exec"), env)
    return type("ActualCoordinatorMethods", (Fixture,),
                {n: env[n] for n in ("get_dataset_schema", "_reset_state")})()


class Dataset:
    def __init__(self):
        self.current = "null"
        self.calls = 0

    def schema(self):
        self.calls += 1
        return self.current


class Fixture:
    def __init__(self):
        self._dataset_state_lock = Lock()
        self._schema = None
        self._base_dataset = Dataset()
        self.active = False
        self._current_executor = SimpleNamespace(is_alive=lambda: self.active)
        self._n = 2
        self._finished_splits = set()
        self._next_bundle = {}
        self._gen_epoch_error = None

    def invalidate_after_success(self):
        """Controlled intervention only, not a proposed production code path."""
        if self.active:
            raise RuntimeError("intervention requires completed execution")
        with self._dataset_state_lock:
            self._schema = None


class SplitSchemaContract(unittest.TestCase):
    def test_early_query_and_shared_cache(self):
        for name in PINS:
            with self.subTest(coordinator=name):
                obj = load(name)
                self.assertEqual(obj.get_dataset_schema(), "null")
                obj._base_dataset.current = "double"
                # A second reader sharing the same coordinator sees stale data.
                self.assertEqual(obj.get_dataset_schema(), "null")
                self.assertEqual(obj._base_dataset.calls, 1)
                # Controlled intervention verifies that the underlying dataset
                # now holds the new value — cache lifetime is the boundary.
                obj.invalidate_after_success()
                self.assertEqual(obj.get_dataset_schema(), "double")
                self.assertEqual(obj._base_dataset.calls, 2)

    def test_actual_epoch_reset_does_not_invalidate_schema(self):
        for name in PINS:
            with self.subTest(coordinator=name):
                obj = load(name)
                obj._base_dataset.current = "int32"
                self.assertEqual(obj.get_dataset_schema(), "int32")
                obj._reset_state()
                obj._base_dataset.current = "int64"
                self.assertEqual(obj.get_dataset_schema(), "int32")
                obj.invalidate_after_success()
                self.assertEqual(obj.get_dataset_schema(), "int64")

    def test_uncached_active_execution_is_rejected(self):
        for name in PINS:
            with self.subTest(coordinator=name):
                obj = load(name)
                obj.active = True
                with self.assertRaisesRegex(RuntimeError, "active dataset execution"):
                    obj.get_dataset_schema()
                with self.assertRaisesRegex(RuntimeError, "completed execution"):
                    obj.invalidate_after_success()
                self.assertEqual(obj._base_dataset.calls, 0)
                obj.active = False
                self.assertEqual(obj.get_dataset_schema(), "null")
                obj.active = True
                # Cached reads are intentionally permitted by the original.
                self.assertEqual(obj.get_dataset_schema(), "null")
                self.assertEqual(obj._base_dataset.calls, 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
