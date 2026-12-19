"""CPU boundary regression for Ray #68936; compare the upstream fix with its parent.

All executable upstream bodies are extracted from immutable, blob-verified source.
Use --source-dir for an offline run with before.py, after.py, trainer_utils.py.
No Ray runtime, Transformers installation, or training is required.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from urllib.request import urlopen

RAY_PATH = "python/ray/train/huggingface/transformers/_transformers_utils.py"
PINS = {
    "before.py": ("ray-project/ray", "789ae77a3dcaf8d87f2a7359b05219b5d89db0f1", RAY_PATH,
                  "1487dabe21c34d7ea0270eb114b0f2c6b21ed7fa"),
    "after.py": ("ray-project/ray", "03384c47b42c5a2aa812f7abd7dcc9a868ba18af", RAY_PATH,
                 "36c2a4268ba5ebfca4ca260f9ee735ba4269db61"),
    "trainer_utils.py": ("huggingface/transformers", "e7b5b964e6f64923f2770208178f3ed367978895",
                         "src/transformers/trainer_utils.py", "a662a9fcee1ce72eb4cc5755cb8d676246471909"),
}
SOURCE_DIR = None


def verified_source(name):
    repo, revision, path, expected = PINS[name]
    if SOURCE_DIR is None:
        with urlopen(f"https://raw.githubusercontent.com/{repo}/{revision}/{path}", timeout=20) as response:
            data = response.read(2_000_001)
    else:
        data = (SOURCE_DIR / name).read_bytes()
    if len(data) > 2_000_000:
        raise ValueError(f"{name}: source too large")
    actual = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if actual != expected:
        raise ValueError(f"{name}: blob mismatch: {actual} != {expected}")
    return ast.parse(data, filename=name)


def execute_nodes(nodes, namespace):
    tree = ast.Module(body=nodes, type_ignores=[])
    exec(compile(ast.fix_missing_locations(tree), "<verified upstream AST>", "exec"), namespace)
    return namespace


def named(nodes, name, kind):
    matches = [node for node in nodes if isinstance(node, kind) and node.name == name]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one {name}")
    return matches[0]


def assignment(nodes, name):
    matches = [node for node in nodes if isinstance(node, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one assignment to {name}")
    return matches[0]


def build_callback(source, helper, report):
    # Execute the real checkpoint selector and its constants, not a guessed mock.
    helper_ns = execute_nodes(
        [assignment(helper.body, "PREFIX_CHECKPOINT_DIR"),
         assignment(helper.body, "_re_checkpoint"),
         named(helper.body, "get_last_checkpoint", ast.FunctionDef)],
        {"os": os, "re": re},
    )
    cls = named(source.body, "RayTrainReportCallback", ast.ClassDef)
    # The unmodified callback method executes real filesystem copying.
    # Only the distributed Ray reporting boundary is adapted.
    env = execute_nodes([named(cls.body, "on_save", ast.FunctionDef)], {
        "Any": object, "Path": Path, "TemporaryDirectory": TemporaryDirectory,
        "shutil": shutil, "PREFIX_CHECKPOINT_DIR": helper_ns["PREFIX_CHECKPOINT_DIR"],
        "transformers": SimpleNamespace(trainer=SimpleNamespace(
            get_last_checkpoint=helper_ns["get_last_checkpoint"])),
        "Checkpoint": SimpleNamespace(from_directory=Path),
        "ray": SimpleNamespace(train=SimpleNamespace(report=report)),
    })
    constant = ast.literal_eval(assignment(cls.body, "CHECKPOINT_NAME").value)
    return env["on_save"], SimpleNamespace(CHECKPOINT_NAME=constant)


class ProvenanceContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = verified_source("before.py")
        cls.after = verified_source("after.py")
        cls.helper = verified_source("trainer_utils.py")

    def observe(self, source, output_dir, step=2):
        results = []

        def report(metrics, checkpoint):
            copied = None
            if checkpoint is not None:
                copied = {str(p.relative_to(checkpoint)): p.read_text()
                          for p in checkpoint.rglob("*") if p.is_file()}
            results.append((metrics, copied))

        callback, instance = build_callback(source, self.helper, report)
        callback(instance, SimpleNamespace(output_dir=output_dir),
                 SimpleNamespace(global_step=step, log_history=[{"loss": 1.0}, {"loss": 0.5, "step": step}]),
                 None)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][0], {"loss": 0.5, "step": step})
        return results[0][1]

    def test_restart_prefers_current_step_and_preserves_local_shard(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for step in (2, 8):
                ckpt = root / f"checkpoint-{step}"
                ckpt.mkdir()
                (ckpt / "marker").write_text(str(step))
            (root / "checkpoint-2" / "rng_state_1.pth").write_text("rank1")
            self.assertEqual(self.observe(self.before, tmp), {"checkpoint/marker": "8"})
            self.assertEqual(self.observe(self.after, tmp), {
                "checkpoint/marker": "2", "checkpoint/rng_state_1.pth": "rank1"})

    def test_missing_current_checkpoint_never_falls_back_to_stale(self):
        with TemporaryDirectory() as tmp:
            stale = Path(tmp) / "checkpoint-8"
            stale.mkdir()
            (stale / "marker").write_text("stale")
            self.assertEqual(self.observe(self.before, tmp), {"checkpoint/marker": "stale"})
            self.assertIsNone(self.observe(self.after, tmp))

    def test_missing_output_directory_reports_without_checkpoint(self):
        with TemporaryDirectory() as tmp:
            missing = str(Path(tmp) / "missing")
            with self.assertRaises(FileNotFoundError):
                self.observe(self.before, missing)
            self.assertIsNone(self.observe(self.after, missing))

    def test_no_checkpoint_in_existing_directory(self):
        with TemporaryDirectory() as tmp:
            self.assertIsNone(self.observe(self.before, tmp))
            self.assertIsNone(self.observe(self.after, tmp))

    def test_none_output_directory(self):
        # The fixed callback explicitly avoids a directory lookup.
        self.assertIsNone(self.observe(self.after, None))

    def test_current_checkpoint_must_be_directory(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / "checkpoint-2").write_text("not a directory")
            self.assertIsNone(self.observe(self.before, tmp))
            self.assertIsNone(self.observe(self.after, tmp))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
