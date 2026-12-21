"""Compare vLLM #54230 against its base using a controlled shard-decoder boundary."""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
import concurrent.futures
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.request import urlopen

PATH = "vllm/model_executor/model_loader/weight_utils.py"
PINS = {
    "0-base-weight_utils.py": ("vllm-project/vllm", "6cddad414ee46796f21aaf7b8643a6e7a00c09b5", "772835c9f1274dd630e5bc2884b1668627b2d20a"),
    "0-candidate-weight_utils.py": ("Leonccaa/vllm", "2711f90a11f894d392b518605e4237cb5c174ccd", "e2319af864dd8ac6fdc793ebef8b992f0153eff3"),
}
SOURCE_DIR = None


def load_source(name):
    repo, rev, expected = PINS[name]
    if SOURCE_DIR is None:
        with urlopen(f"https://raw.githubusercontent.com/{repo}/{rev}/{PATH}", timeout=20) as response:
            data = response.read(2_000_001)
    else:
        data = (SOURCE_DIR / name).read_bytes()
    actual = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if len(data) > 2_000_000 or actual != expected:
        raise ValueError(f"{name}: source size or blob mismatch")
    return ast.parse(data)


def extract(source, names):
    # Execute only explicitly selected upstream functions. Controlled decoder
    # returns scalar marker values; no actual safetensors or torch import.
    nodes = [n for n in source.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if {n.name for n in nodes} != set(names) or len(nodes) != len(names):
        raise ValueError("unexpected upstream function set")
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)

    def decode(path, device):
        if device != "cpu":
            raise ValueError("unexpected decoder device")
        return json.loads(Path(path).read_text())

    @contextmanager
    def header_open(path, framework):
        if framework != "pt":
            raise ValueError("unexpected framework")
        yield decode(path, "cpu")

    env = {"concurrent": concurrent, "tqdm": lambda x, **kwargs: x,
           "enable_tqdm": bool, "_BAR_FORMAT": "", "load_file": decode,
           "safe_open": header_open, "os": os, "json": json, "defaultdict": defaultdict}
    tree = ast.Module(body=[future, *nodes], type_ignores=[])
    exec(compile(ast.fix_missing_locations(tree), "<verified upstream AST>", "exec"), env)
    return env


class ShardIndexContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        iterator = "multi_thread_safetensors_weights_iterator"
        cls.base = extract(load_source("0-base-weight_utils.py"), [iterator])
        cls.patch = extract(load_source("0-candidate-weight_utils.py"),
                            [iterator, "get_safetensors_index_weights_by_file"])

    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.paths = [str(self.root / "a.safetensors"), str(self.root / "b.safetensors")]
        self.index = "model.safetensors.index.json"

    def fixtures(self, second, *, with_index=True):
        Path(self.paths[0]).write_text(json.dumps({"main": 1}))
        Path(self.paths[1]).write_text(json.dumps(second))
        if with_index:
            (self.root / self.index).write_text(json.dumps({"weight_map": {
                "main": "a.safetensors", "aux": "b.safetensors"}}))

    def allowlist(self):
        return self.patch["get_safetensors_index_weights_by_file"](
            str(self.root), self.index, self.paths)

    def loaded(self, patched, allowlist=None):
        fn = (self.patch if patched else self.base)["multi_thread_safetensors_weights_iterator"]
        kwargs = {"indexed_weights_by_file": allowlist} if patched else {}
        return Counter(fn(self.paths, False, max_workers=2, **kwargs))

    def test_duplicates_and_unindexed_keys_filtered(self):
        self.fixtures({"main": 99, "aux": 2, "extra": 3})
        self.assertEqual(self.loaded(False), Counter({("main", 1): 1, ("main", 99): 1, ("aux", 2): 1, ("extra", 3): 1}))
        allowlist = self.allowlist()
        self.assertEqual(allowlist, {self.paths[0]: {"main"}, self.paths[1]: {"aux"}})
        self.assertEqual(self.loaded(True, allowlist), Counter({("main", 1): 1, ("aux", 2): 1}))

    def test_clean_index_preserves_existing_path(self):
        self.fixtures({"aux": 2})
        self.assertIsNone(self.allowlist())
        self.assertEqual(self.loaded(False), self.loaded(True))

    def test_no_index_preserves_existing_path(self):
        self.fixtures({"main": 99, "aux": 2}, with_index=False)
        self.assertIsNone(self.allowlist())
        self.assertEqual(self.loaded(False), self.loaded(True))

    def test_explicit_allowlist_rejects_uncovered_shard(self):
        self.fixtures({"aux": 2})
        with self.assertRaisesRegex(ValueError, "not present in the checkpoint index"):
            self.loaded(True, {self.paths[0]: {"main"}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
