"""Portable preflight contract tests; binary tests live in vllm_shard_runtime."""
from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
import unittest

from strict_safetensors_index import IndexIntegrityError, strict_allowlist


@contextmanager
def header(path, framework):
    assert framework == "pt"
    yield json.loads(Path(path).read_text())


class StrictIndexTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.index = self.root / "model.safetensors.index.json"
        self.a = self.root / "a.safetensors"
        self.b = self.root / "b.safetensors"
        self.a.write_text('{"main": 1}')
        self.b.write_text('{"aux": 2, "main": 9, "extra": 7}')
        self.index.write_text('{"weight_map": {"main":"a.safetensors","aux":"b.safetensors"}}')

    def check(self, paths=None):
        return strict_allowlist(self.root, self.index.name,
                                [str(self.a), str(self.b)] if paths is None else paths, header)

    def test_exact_allowlist_with_extras(self):
        self.assertEqual(self.check(), {str(self.a): {"main"}, str(self.b): {"aux"}})

    def test_absent_index_preserves_fallback(self):
        self.index.unlink()
        self.assertIsNone(self.check())

    def test_nonexistent_declared_tensor(self):
        self.b.write_text('{"main": 1}')
        with self.assertRaisesRegex(IndexIntegrityError, "missing declared tensors"):
            self.check()

    def test_missing_and_uncovered_shards(self):
        with self.assertRaisesRegex(IndexIntegrityError, "selected shards"):
            self.check([str(self.a)])
        c = self.root / "c.safetensors"
        c.write_text('{"extra": 1}')
        with self.assertRaisesRegex(IndexIntegrityError, "selected shards"):
            self.check([str(self.a), str(self.b), str(c)])
        self.b.unlink()
        with self.assertRaisesRegex(IndexIntegrityError, "missing or out-of-root"):
            self.check()

    def test_malformed_duplicate_and_traversal_index(self):
        for value in ('{', '[]', '{"weight_map":{}}',
                      '{"weight_map":{"main":"a.safetensors","main":"b.safetensors"}}',
                      '{"weight_map":{"main":"../a.safetensors"}}',
                      '{"weight_map":{"main":0}}'):
            with self.subTest(value=value):
                self.index.write_text(value)
                with self.assertRaises(IndexIntegrityError):
                    self.check()

    def test_path_alias_and_bad_header(self):
        with self.assertRaisesRegex(IndexIntegrityError, "duplicate selected shard"):
            self.check([str(self.a), str(self.b), str(self.a)])
        self.b.write_text('broken')
        with self.assertRaisesRegex(IndexIntegrityError, "invalid shard header"):
            self.check()

    def test_symlink_escape_and_dangling_index(self):
        with tempfile.TemporaryDirectory() as external:
            outside = Path(external) / "external.safetensors"
            outside.write_text('{"aux": 2}')
            self.b.unlink()
            self.b.symlink_to(outside)
            with self.assertRaisesRegex(IndexIntegrityError, "out-of-root"):
                self.check()
        self.index.unlink()
        self.index.symlink_to(self.root / "not-present.json")
        with self.assertRaises(IndexIntegrityError):
            self.check()


if __name__ == "__main__":
    unittest.main()
