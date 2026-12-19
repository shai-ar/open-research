"""Actual local RLlib Torch learners and Checkpointable disk save/restore."""
import argparse
import hashlib
import importlib
from pathlib import Path
import tempfile
import unittest

import gymnasium as gym
import ray
from ray.rllib.algorithms.ppo import PPOConfig
from ray.rllib.algorithms.appo import APPOConfig
from ray.rllib.utils.numpy import convert_to_numpy
import torch

import ray_kl_restore as source


def candidate_class(alg, config):
    clsname = "PPOLearner" if alg == "ppo" else "APPOLearner"
    module = importlib.import_module(f"ray.rllib.algorithms.{alg}.{alg}_learner")
    path = Path(module.__file__)
    raw = path.read_bytes()
    expected = source.PINS[f"2-base-{alg}_learner.py"][3]
    if hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() != expected:
        raise AssertionError("Installed base learner source pin mismatch")
    tree = source.source(f"2-candidate-{alg}_learner.py")
    env = {"Base": config.learner_class, "__name__": __name__,
           "LEARNER_STATE_CURR_KL_COEFFS_KEY": source.KL,
           "convert_to_numpy": convert_to_numpy}
    name = f"Candidate{clsname}"
    kind = source.define(tree, name, "Base",
                         source.methods(tree, clsname, {"get_state", "set_state"}, 2), env)
    # Checkpointable serializes the learner class; make the locally generated
    # class discoverable while saving only self-created trusted test artifacts.
    globals()[name] = kind
    return kind


class RealLearnerCheckpoint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if ray.__commit__ != source.BASE[1]:
            raise AssertionError("Wheel does not match pinned Ray base commit")
        print(f"Ray {ray.__version__} {ray.__commit__}; Torch {torch.__version__}; "
              f"gymnasium {gym.__version__}", flush=True)
        ray.init(num_cpus=2, include_dashboard=False, log_to_driver=False)
        cls.addClassCleanup(ray.shutdown)

    def test_actual_disk_roundtrip(self):
        for alg, factory in (("ppo", PPOConfig), ("appo", APPOConfig)):
            for patched in (False, True):
                with self.subTest(alg=alg, patched=patched), tempfile.TemporaryDirectory() as tmp:
                    env = gym.make("CartPole-v1")
                    self.addCleanup(env.close)
                    def config():
                        cfg = (factory().environment("CartPole-v1").framework("torch")
                               .env_runners(num_env_runners=0)
                               .learners(num_learners=0, num_gpus_per_learner=0))
                        if patched:
                            cfg.learners(learner_class=candidate_class(alg, cfg))
                        return cfg
                    original = config().build_learner(env=env)
                    self.addCleanup(original.shutdown)
                    mid, = original.module.keys()
                    initial = float(original.curr_kl_coeffs_per_module[mid].item())
                    self.assertNotEqual(initial, 0.0625)
                    original.curr_kl_coeffs_per_module[mid] = original._get_tensor_variable(0.0625)
                    self.assertIsInstance(original.curr_kl_coeffs_per_module[mid], torch.Tensor)
                    self.assertEqual(source.KL in original.get_state(), patched)
                    checkpoint = original.save_to_path(Path(tmp) / "learner")
                    self.assertTrue((Path(checkpoint) / original.METADATA_FILE_NAME).is_file())
                    self.assertTrue((Path(checkpoint) / (original.STATE_FILE_NAME + ".pkl")).is_file())
                    restored = config().build_learner(env=env)
                    self.addCleanup(restored.shutdown)
                    restored.restore_from_path(checkpoint)
                    value = float(restored.curr_kl_coeffs_per_module[mid].item())
                    self.assertAlmostEqual(value, 0.0625 if patched else initial, places=6)
                    if patched:
                        self.assertNotIn(source.KL, restored.get_state(components="optimizer"))
                        self.assertIn(source.KL, restored.get_state(components=source.KL))
                    print(f"{alg} patched={patched}: initial={initial}, restored={value}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    source.SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
