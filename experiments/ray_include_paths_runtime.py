"""Actual Ray Data local CPU reader regression with an exact upstream wheel.

This is an independent internal comparison, not an upstream patch.
"""
import ast
import copy
import hashlib
import importlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy
import pandas
import pyarrow
import ray
from ray.data.context import DataContext

from ray_include_paths import REVISION, BLOB, GUARD


def blob(path):
    data = path.read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


class ReaderRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(os.environ["UPSTREAM_RAY_PATH"]).resolve()
        sha = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        if sha != REVISION or ray.__commit__ != REVISION:
            raise AssertionError(f"Pin mismatch: checkout={sha}, wheel={ray.__commit__}")
        if subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True):
            raise AssertionError("Source checkout is not clean")
        source = root / "python/ray/data/read_api.py"
        api = importlib.import_module("ray.data.read_api")
        if blob(source) != BLOB or blob(Path(api.__file__)) != BLOB:
            raise AssertionError("Source or wheel read_api blob mismatch")
        print(f"Ray {ray.__version__} {ray.__commit__}; Arrow {pyarrow.__version__}; "
              f"pandas {pandas.__version__}; NumPy {numpy.__version__}", flush=True)
        cls.baseline = {name: getattr(api, name) for name in ("read_csv", "read_json")}
        cls.candidate = {}
        # Compile only the added validation in the exact reader functions.
        # All underlying Ray globals, datasource classes and workers are real.
        for node in ast.parse(source.read_bytes()).body:
            if isinstance(node, ast.FunctionDef) and node.name in cls.baseline:
                node = copy.deepcopy(node)
                node.body[1:1] = ast.parse(GUARD).body
                env = dict(vars(api))
                future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
                tree = ast.fix_missing_locations(ast.Module(body=[future, node], type_ignores=[]))
                exec(compile(tree, str(source), "exec"), env)
                cls.candidate[node.name] = env[node.name]
        assert set(cls.candidate) == set(cls.baseline)
        ray.init(num_cpus=2, include_dashboard=False, log_to_driver=False)
        cls.addClassCleanup(ray.shutdown)

    def test_real_materialization_and_guard(self):
        context = DataContext.get_current()
        original = context.use_datasource_v2
        self.addCleanup(setattr, context, "use_datasource_v2", original)
        with tempfile.TemporaryDirectory() as tmp:
            csv = Path(tmp) / "data.csv"
            jsonl = Path(tmp) / "data.jsonl"
            csv.write_text("id\n1\n2\n", encoding="utf-8")
            jsonl.write_text('{"id": 1}\n{"id": 2}\n', encoding="utf-8")
            for v2 in (False, True):
                context.use_datasource_v2 = v2
                for name, file, kwargs in (
                    ("read_csv", csv, {}),
                    ("read_json", jsonl, {"lines": False}),
                    ("read_json", jsonl, {"lines": True}),
                ):
                    with self.subTest(v2=v2, reader=name, kwargs=kwargs):
                        def rows(reader, value):
                            ds = reader(str(file), include_paths=value, **kwargs)
                            self.assertEqual(type(ds._logical_plan.dag).__name__,
                                             "ReadFiles" if v2 else "Read")
                            output = sorted(ds.take_all(), key=lambda row: row["id"])
                            self.assertEqual([row["id"] for row in output], [1, 2])
                            return output
                        bad = rows(self.baseline[name], "src")
                        self.assertTrue(all("path" in row and "src" not in row for row in bad))
                        rows(self.baseline[name], "")
                        for flag in (True, False):
                            baseline = rows(self.baseline[name], flag)
                            self.assertTrue(all(("path" in row) is flag for row in baseline))
                            if flag:
                                self.assertTrue(all(Path(row["path"]).name == file.name for row in baseline))
                            self.assertEqual(rows(self.candidate[name], flag), baseline)
                        for value in ("src", "", None, 0, 1, [], {}):
                            with self.assertRaisesRegex(TypeError, "include_paths must be a bool"):
                                self.candidate[name](str(file), include_paths=value, **kwargs)
                        print(f"verified {name} v2={v2} {kwargs}", flush=True)


if __name__ == "__main__":
    unittest.main()
