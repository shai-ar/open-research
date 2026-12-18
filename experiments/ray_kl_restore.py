"""PPO/APPO KL state serialization comparison of Ray #68976 against its base."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from urllib.request import urlopen

ROOT = "python/ray/rllib/"
BASE = ("ray-project/ray", "06565464ef203818cebf05d1cba349473d38d015")
PATCH = ("Niqnil/ray", "2f5afc51179acfbc69d39ba0138b19719e803e09")
PINS = {
    "2-base-ppo_learner.py": (*BASE, ROOT + "algorithms/ppo/ppo_learner.py", "09dc871e8b8c2d2ed81e11911c55d5b0df174fcc"),
    "2-candidate-ppo_learner.py": (*PATCH, ROOT + "algorithms/ppo/ppo_learner.py", "912dac27b03200c9973ef3a7feeffcaad4868d67"),
    "2-base-appo_learner.py": (*BASE, ROOT + "algorithms/appo/appo_learner.py", "9570fcbe64d39aea3d0f2c8c257195a2f4ec51b2"),
    "2-candidate-appo_learner.py": (*PATCH, ROOT + "algorithms/appo/appo_learner.py", "8662acfeff491c5667567b537449fc6ad9a37798"),
    "2-base-learner.py": (*BASE, ROOT + "core/learner/learner.py", "70334ae0add05e53ef283161ef6297116a9617f7"),
    "2-base-checkpoints.py": (*BASE, ROOT + "utils/checkpoints.py", "89130e2d14467ace69ea38071f24756c2cb05b61"),
}
SOURCE_DIR = None
KL = "curr_kl_coeffs"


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


def methods(tree, class_name, names, expected):
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name)
    found = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if len(found) != expected:
        raise ValueError(f"{class_name}: unexpected state method count")
    for n in found:
        n.decorator_list = []
    return found


class Module(dict):
    def get_state(self, **kwargs):
        return {"weights": 7}

    def set_state(self, state):
        self.restored = state


class Fixture:
    def __init__(self):
        self.module = Module(default=object())
        self.curr_kl_coeffs_per_module = {"default": 1.0}
        self._weights_seq_no = 1
        self.config = SimpleNamespace(policies_to_train=None, multi_agent=lambda **kw: None)
        self.metrics = SimpleNamespace(get_state=lambda: {"metric": 2}, set_state=lambda s: None)

    def _check_is_built(self):
        pass

    def _get_optimizer_state(self):
        return {"momentum": 3}

    def _set_optimizer_state(self, state):
        self.restored_optimizer = state

    def _get_tensor_variable(self, x):
        return float(x)


def force_list(value):
    return [] if value is None else [value] if isinstance(value, str) else list(value)


def define(tree, name, base, body, env):
    cls = ast.ClassDef(name=name, bases=[ast.Name(id=base, ctx=ast.Load())], keywords=[],
                       body=body or [ast.Pass()], decorator_list=[], type_params=[])
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[future, cls], type_ignores=[])),
                 "<verified upstream AST>", "exec"), env)
    return env[name]


class RestoreContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cp = source("2-base-checkpoints.py")
        learner = source("2-base-learner.py")
        cls.variants = {}
        for alg, cls_name in (("ppo", "PPOLearner"), ("appo", "APPOLearner")):
            for variant in ("base", "candidate"):
                env = {"Fixture": Fixture, "force_list": force_list,
                       "LEARNER_STATE_CURR_KL_COEFFS_KEY": KL, "convert_to_numpy": float,
                       "COMPONENT_RL_MODULE": "rl_module", "COMPONENT_OPTIMIZER": "optimizer",
                       "COMPONENT_METRICS_LOGGER": "metrics_logger", "WEIGHTS_SEQ_NO": "weights_seq_no"}
                define(cp, "Checkpointable", "Fixture",
                       methods(cp, "Checkpointable", {"_check_component", "_get_subcomponents"}, 2), env)
                define(learner, "Learner", "Checkpointable",
                       methods(learner, "Learner", {"get_state", "set_state"}, 2), env)
                alg_tree = source(f"2-{variant}-{alg}_learner.py")
                cls.variants[alg, variant] = define(alg_tree, cls_name, "Learner",
                    methods(alg_tree, cls_name, {"get_state", "set_state"}, 0 if variant == "base" else 2), env)

    def test_roundtrip_preserves_adapted_coefficients(self):
        for alg in ("ppo", "appo"):
            with self.subTest(alg=alg):
                for variant in ("base", "candidate"):
                    kind = self.variants[alg, variant]
                    original = kind()
                    original.curr_kl_coeffs_per_module["default"] = 0.0625
                    snapshot = json.loads(json.dumps(original.get_state()))
                    self.assertEqual(KL in snapshot, variant == "candidate")
                    restored = kind()
                    restored.set_state(snapshot)
                    self.assertEqual(restored.restored_optimizer, {"momentum": 3})
                    self.assertEqual(restored.curr_kl_coeffs_per_module["default"],
                                     1.0 if variant == "base" else 0.0625)

    def test_component_filters(self):
        for alg in ("ppo", "appo"):
            obj = self.variants[alg, "candidate"]()
            self.assertNotIn(KL, obj.get_state(components="optimizer"))
            self.assertNotIn(KL, obj.get_state(not_components=KL))
            self.assertIn(KL, obj.get_state(components=KL))
            self.assertNotIn("optimizer", obj.get_state(components=KL))

    def test_old_state_and_unknown_module(self):
        for alg in ("ppo", "appo"):
            obj = self.variants[alg, "candidate"]()
            obj.set_state({})
            self.assertEqual(obj.curr_kl_coeffs_per_module["default"], 1.0)
            obj.set_state({KL: {"default": 0.25, "unknown": 2.0}})
            self.assertEqual(obj.curr_kl_coeffs_per_module, {"default": 0.25})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
