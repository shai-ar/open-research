"""Reproduce the Mooncake patch/fixture binding bug without running the long wait."""
from __future__ import annotations

import argparse
import ast
import hashlib
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.request import urlopen

ROOT = "tests/v1/kv_connector/unit/"
BASE = ("vllm-project/vllm", "314684e7ec721d57e73d860185b84dd602703d87")
PATCH = ("CAICAIIs/vllm", "94287c506b7c27056b73f0aef0fff13057707a8d")
MERGED = ("vllm-project/vllm", "60ff48ebfcb87e258daf392c6ca78916e521dcc6")
PINS = {
    "11-base-test_mooncake_connector.py": (*BASE, ROOT + "test_mooncake_connector.py", "fa9f9c802f622d6f465b537ab906d15273e8d477"),
    "11-candidate-test_mooncake_connector.py": (*PATCH, ROOT + "test_mooncake_connector.py", "e5823c7055657523011c2dca099cf0fd66e3a3c1"),
    "11-base-test_mooncake_connector_hma.py": (*BASE, ROOT + "test_mooncake_connector_hma.py", "124b6a9ffbef2e781141236fe7d4e1d3cd23a19c"),
    "11-candidate-test_mooncake_connector_hma.py": (*PATCH, ROOT + "test_mooncake_connector_hma.py", "ee8678a9dcf5682b83eb597ce594637641621797"),
    "11-merged-test_mooncake_connector.py": (*MERGED, ROOT + "test_mooncake_connector.py", "e5823c7055657523011c2dca099cf0fd66e3a3c1"),
    "11-merged-test_mooncake_connector_hma.py": (*MERGED, ROOT + "test_mooncake_connector_hma.py", "ee8678a9dcf5682b83eb597ce594637641621797"),
}
TARGET = "vllm.distributed.kv_transfer.kv_connector.v1.mooncake.mooncake_connector._load_transfer_engine"
KEY = "VLLM_MOONCAKE_ABORT_REQUEST_TIMEOUT"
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


def probe(tree, name, candidate):
    func = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == name)
    direct_patches = [n for n in func.decorator_list if isinstance(n, ast.Call)
                      and isinstance(n.func, ast.Name) and n.func.id == "patch"]
    if len(direct_patches) != (0 if candidate else 1):
        raise ValueError("unexpected decorator count")
    if direct_patches and ast.literal_eval(direct_patches[0].args[0]) != TARGET:
        raise ValueError("unexpected patch target")
    matches = [
        n for n in ast.walk(func) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
        and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == "setenv"
        and isinstance(n.value.func.value, ast.Name) and n.value.func.value.id == "monkeypatch"
        and len(n.value.args) == 2 and isinstance(n.value.args[0], ast.Constant)
        and n.value.args[0].value == KEY
    ]
    if len(matches) != 1:
        raise ValueError("unexpected source setenv call count")
    body = ast.FunctionDef(name="probe", args=func.args, body=matches,
                           decorator_list=direct_patches, type_params=[])
    env = {"patch": patch, "FakeMooncakeWrapper": object()}
    modules = {}
    parts = TARGET.split(".")[:-1]
    for i in range(1, len(parts) + 1):
        path = ".".join(parts[:i])
        module = ModuleType(path)
        module.__path__ = []
        modules[path] = module
        if i > 1:
            setattr(modules[".".join(parts[:i - 1])], parts[i - 1], module)
    setattr(modules[".".join(parts)], "_load_transfer_engine", lambda: None)
    with patch.dict(sys.modules, modules), patch.dict(os.environ):
        os.environ.pop(KEY, None)
        exec(compile(ast.fix_missing_locations(ast.Module(body=[body], type_ignores=[])),
                     "<verified upstream decorator and setenv expression>", "exec"), env)
        params = {"d_tp_size": 1} if "heterogeneous" in name else {}
        # pytest omits positional fixtures consumed by patch-injected mocks.
        # The probe reproduces this call boundary without importing pytest.
        if candidate:
            params["monkeypatch"] = SimpleNamespace(setenv=lambda k, v: os.environ.__setitem__(k, v))
        env["probe"](**params)
        return os.environ.get(KEY)


class FixtureContract(unittest.TestCase):
    def test_patch_injection_shadows_fixture_in_all_four_tests(self):
        tests = {
            "test_mooncake_connector.py": ("test_kv_producer", "test_kv_producer_heterogeneous_tp"),
            "test_mooncake_connector_hma.py": ("test_build_transfer_params_multi_group_trimming",
                                               "test_build_transfer_params_group_count_mismatch"),
        }
        for filename, names in tests.items():
            before = source("11-base-" + filename)
            after = source("11-candidate-" + filename)
            merged = source("11-merged-" + filename)
            for name in names:
                with self.subTest(name=name):
                    self.assertIsNone(probe(before, name, False))
                    self.assertEqual(probe(after, name, True), "5")
                    self.assertEqual(probe(merged, name, True), "5")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
