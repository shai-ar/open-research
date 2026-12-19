"""Actual pytest and pytest-asyncio fixture-binding reproduction.

Only the original signatures, decorators and environment-setting statements
are projected; the transfer engine and full GPU connector suite are excluded.
"""
import argparse
import ast
import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import vllm_mooncake_fixture as source

TESTS = {
    "test_mooncake_connector.py": ("test_kv_producer", "test_kv_producer_heterogeneous_tp"),
    "test_mooncake_connector_hma.py": ("test_build_transfer_params_multi_group_trimming",
                                       "test_build_transfer_params_group_count_mismatch"),
}

HEADER = """
import os
import sys
import pytest
from types import ModuleType
from unittest.mock import patch

FakeMooncakeWrapper = object()
parts = TARGET.split(".")[:-1]
for i in range(1, len(parts) + 1):
    path = ".".join(parts[:i])
    module = ModuleType(path)
    module.__path__ = []
    sys.modules[path] = module
    if i > 1:
        setattr(sys.modules[".".join(parts[:i-1])], parts[i-1], module)
setattr(sys.modules[".".join(parts)], "_load_transfer_engine", lambda: None)
"""


def projected(revision, filename, names):
    tree = source.source(f"11-{revision}-{filename}")
    code = [f"TARGET = {source.TARGET!r}", HEADER]
    for name in names:
        node = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == name)
        node = copy.deepcopy(node)
        statements = [n for n in ast.walk(node) if isinstance(n, ast.Expr)
                      and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)
                      and n.value.func.attr == "setenv"
                      and isinstance(n.value.func.value, ast.Name)
                      and n.value.func.value.id == "monkeypatch"
                      and len(n.value.args) == 2 and isinstance(n.value.args[0], ast.Constant)
                      and n.value.args[0].value == source.KEY]
        if len(statements) != 1:
            raise ValueError(f"{name}: unexpected setenv count")
        node.body = statements + ast.parse(
            f"assert os.environ.get({source.KEY!r}) == '5', 'expected configured timeout'").body
        code.append(ast.unparse(ast.fix_missing_locations(node)))
    return "\n\n".join(code) + "\n"


def run(revision):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for filename, names in TESTS.items():
            (root / filename).write_text(projected(revision, filename, names))
        env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        env.pop(source.KEY, None)
        xml = root / "report.xml"
        cmd = [sys.executable, "-m", "pytest", "-p", "pytest_asyncio.plugin",
               "-o", "asyncio_default_fixture_loop_scope=function", "-q"]
        collected = subprocess.run(cmd + ["--collect-only"], cwd=root, env=env,
                                   capture_output=True, text=True, timeout=30)
        print(f"{revision} collection:\n{collected.stdout}", flush=True)
        if collected.returncode or "5 tests collected" not in collected.stdout:
            raise RuntimeError(f"Collection failed: {collected.stderr}")
        result = subprocess.run(cmd + [f"--junitxml={xml}"], cwd=root, env=env,
                                capture_output=True, text=True, timeout=30)
        print(f"{revision} execution:\n{result.stdout}\n{result.stderr}", flush=True)
        cases = ET.parse(xml).findall(".//testcase")
        if len(cases) != 5 or any(c.find("error") is not None or c.find("skipped") is not None
                                  for c in cases):
            raise AssertionError("Unexpected collection, setup or skipped cases")
        failures = [c.find("failure") for c in cases if c.find("failure") is not None]
        if revision == "base":
            assert result.returncode == 1 and len(failures) == 5
            assert all("expected configured timeout" in (f.text or "") for f in failures)
        else:
            assert result.returncode == 0 and not failures
        print(f"{revision}: {len(cases)} collected, {len(failures)} expected assertion failures",
              flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args = parser.parse_args()
    source.SOURCE_DIR = args.source_dir
    for revision in ("base", "candidate", "merged"):
        run(revision)
