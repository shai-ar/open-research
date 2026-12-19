"""Real safetensors files and CPU Torch tensors through pinned loader functions."""
import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest

import safetensors
from safetensors import safe_open
from safetensors.torch import load_file, save_file
import torch

import vllm_shard_index as source
from strict_safetensors_index import IndexIntegrityError, strict_allowlist

ITERATOR = "multi_thread_safetensors_weights_iterator"
INDEX = "model.safetensors.index.json"


def audit(root, paths):
    """Independent completeness oracle: all index assignments exist on disk."""
    declared = json.loads((root / INDEX).read_text())["weight_map"]
    missing = set()
    for name, file in declared.items():
        path = root / file
        if str(path) not in paths:
            missing.add((name, file))
            continue
        with safe_open(str(path), framework="pt") as header:
            if name not in header.keys():
                missing.add((name, file))
    return missing


class BinaryShardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        print(f"Torch {torch.__version__}; safetensors {safetensors.__version__}", flush=True)
        cls.base = source.extract(source.load_source("0-base-weight_utils.py"), [ITERATOR])
        cls.patch = source.extract(source.load_source("0-candidate-weight_utils.py"),
                                   [ITERATOR, "get_safetensors_index_weights_by_file"])
        for env in (cls.base, cls.patch):
            # Real CPU decoder and header inspection used by upstream methods.
            env.update(load_file=load_file, safe_open=safe_open, torch=torch)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.paths = [str(self.root / f"{name}.safetensors") for name in ("a", "b")]
        self.main = torch.tensor([[1., 2.], [3., 4.]], dtype=torch.float32)
        self.aux = torch.tensor([2, 4], dtype=torch.int64)

    def fixtures(self, second, indexed=True):
        save_file({"main": self.main}, self.paths[0])
        save_file(second, self.paths[1])
        if indexed:
            (self.root / INDEX).write_text(json.dumps({"weight_map": {
                "main": "a.safetensors", "aux": "b.safetensors"}}))

    def allowlist(self):
        return self.patch["get_safetensors_index_weights_by_file"](
            str(self.root), INDEX, self.paths)

    def items(self, patched, allowlist=None):
        fn = (self.patch if patched else self.base)[ITERATOR]
        return list(fn(self.paths, False, max_workers=2,
                       **({"indexed_weights_by_file": allowlist} if patched else {})))

    def test_real_duplicate_and_unindexed_tensors(self):
        self.fixtures({"main": torch.full_like(self.main, 99),
                       "aux": self.aux, "extra": torch.tensor([3])})
        self.assertEqual(audit(self.root, self.paths), set())
        base = self.items(False)
        self.assertEqual(Counter(name for name, _ in base), {"main": 2, "aux": 1, "extra": 1})
        expected = {self.paths[0]: {"main"}, self.paths[1]: {"aux"}}
        self.assertEqual(self.allowlist(), expected)
        result = self.items(True, expected)
        self.assertEqual(Counter(name for name, _ in result), {"main": 1, "aux": 1})
        actual = dict(result)
        for key, tensor in (("main", self.main), ("aux", self.aux)):
            self.assertEqual(actual[key].device.type, "cpu")
            self.assertEqual(actual[key].dtype, tensor.dtype)
            torch.testing.assert_close(actual[key], tensor, rtol=0, atol=0)

    def test_clean_index_and_no_index(self):
        for indexed in (True, False):
            with self.subTest(indexed=indexed):
                if not indexed:
                    (self.root / INDEX).unlink()
                self.fixtures({"aux": self.aux}, indexed)
                self.assertIsNone(self.allowlist())
                left, right = dict(self.items(False)), dict(self.items(True))
                self.assertEqual(set(left), set(right))
                for key in left:
                    torch.testing.assert_close(left[key], right[key], rtol=0, atol=0)

    def test_uncovered_shard_rejected_with_explicit_allowlist(self):
        self.fixtures({"aux": self.aux})
        with self.assertRaisesRegex(ValueError, "not present in the checkpoint index"):
            self.items(True, {self.paths[0]: {"main"}})

    def test_missing_index_assignment_remains_a_candidate_limitation(self):
        self.fixtures({"extra": torch.tensor([3])})
        self.assertEqual(audit(self.root, self.paths), {("aux", "b.safetensors")})
        # The filter excludes undesired tensors but does NOT validate that
        # every declared weight exists. Record the gap, do not claim a fix.
        result = self.items(True, self.allowlist())
        self.assertEqual([name for name, _ in result], ["main"])

    def strict(self):
        return strict_allowlist(self.root, INDEX, self.paths, safe_open)

    def test_strict_real_binary_filter_and_tensor_equality(self):
        self.fixtures({"main": torch.full_like(self.main, 99),
                       "aux": self.aux, "extra": torch.tensor([3])})
        result = self.items(True, self.strict())
        self.assertEqual(Counter(name for name, _ in result), {"main": 1, "aux": 1})
        actual = dict(result)
        for key, tensor in (("main", self.main), ("aux", self.aux)):
            self.assertEqual(actual[key].dtype, tensor.dtype)
            torch.testing.assert_close(actual[key], tensor, rtol=0, atol=0)

    def test_strict_real_binary_missing_assignment_rejected(self):
        self.fixtures({"extra": torch.tensor([3])})
        with self.assertRaisesRegex(IndexIntegrityError, "missing declared tensors"):
            self.strict()

    def test_strict_real_binary_selection_and_corruption(self):
        self.fixtures({"aux": self.aux})
        self.assertEqual(self.strict(), {self.paths[0]: {"main"}, self.paths[1]: {"aux"}})
        with self.assertRaisesRegex(IndexIntegrityError, "selected shards"):
            strict_allowlist(self.root, INDEX, self.paths[:1], safe_open)
        Path(self.paths[1]).write_bytes(b"broken header")
        with self.assertRaisesRegex(IndexIntegrityError, "invalid shard header"):
            self.strict()
        Path(self.paths[1]).unlink()
        with self.assertRaisesRegex(IndexIntegrityError, "missing or out-of-root"):
            self.strict()

    def test_strict_real_binary_no_index_and_duplicate_index(self):
        self.fixtures({"aux": self.aux}, indexed=False)
        self.assertIsNone(self.strict())
        (self.root / INDEX).write_text(
            '{"weight_map":{"main":"a.safetensors","main":"b.safetensors"}}')
        with self.assertRaisesRegex(IndexIntegrityError, "duplicate JSON key"):
            self.strict()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    source.SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
