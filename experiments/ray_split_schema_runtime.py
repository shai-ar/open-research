"""Actual Ray pull/push coordinator epochs with Arrow writer conversion."""
import hashlib
import importlib
from pathlib import Path
import unittest

import numpy as np
import pyarrow as pa
import ray
from ray.data.context import DataContext
from ray.data._internal.iterator.push_split_iterator import (
    PushSplitReceiverMixin, streaming_split_push_based,
)

from ray_split_schema import REVISION, PINS


@ray.remote(num_cpus=0)
class Epoch:
    def __init__(self):
        self.value = 0

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


@ray.remote(num_cpus=0, max_concurrency=3)
class Consumer(PushSplitReceiverMixin):
    def __init__(self, iterator):
        self.iterator = iterator

    def schema(self):
        return self.iterator.schema().base_schema

    def consume(self):
        rows = 0
        schemas = []
        for batch in self.iterator.iter_batches(batch_size=None, batch_format="pyarrow"):
            rows += batch.num_rows
            schemas.append(batch.schema)
        return rows, schemas


def cluster_split(ds, push, n):
    return streaming_split_push_based(ds, n) if push else ds.streaming_split(n)


class ActualEpochs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if ray.__commit__ != REVISION:
            raise AssertionError("Ray wheel commit mismatch")
        for path, digest, _ in PINS.values():
            module = importlib.import_module("ray.data._internal.iterator." + Path(path).stem)
            raw = Path(module.__file__).read_bytes()
            if hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() != digest:
                raise AssertionError(f"Installed source mismatch: {path}")
        print(f"Ray {ray.__version__} {ray.__commit__}; Arrow {pa.__version__}", flush=True)
        ray.init(num_cpus=3, include_dashboard=False, log_to_driver=False)
        cls.addClassCleanup(ray.shutdown)
        context = DataContext.get_current()
        context.enforce_schemas = True
        context.target_max_block_size = 128 * 1024
        context.execution_options.preserve_order = True

    def new_consumers(self, ds, push, n):
        actors = [Consumer.remote(iterator) for iterator in cluster_split(ds, push, n)]
        for actor in actors:
            self.addCleanup(ray.kill, actor)
        return actors

    def test_shared_cache_and_real_arrow_conversion(self):
        def transform(batch):
            n = 20_000
            seed = batch.column("seed")[0].as_py()
            return pa.table({"id": np.arange(seed*n, (seed+1)*n, dtype=np.int64),
                             "score": [None]*n if seed == 0 else [0.8]*n})
        for push in (False, True):
            with self.subTest(push=push):
                ds = ray.data.from_arrow([pa.table({"seed": [0]}), pa.table({"seed": [1]})]).map_batches(
                    transform, batch_format="pyarrow", batch_size=None,
                    compute=ray.data.TaskPoolStrategy(size=1))
                actors = self.new_consumers(ds, push, 2)
                before = ray.get(actors[0].schema.remote(), timeout=45)
                self.assertEqual(before.field("score").type, pa.null())
                results = ray.get([actor.consume.remote() for actor in actors], timeout=90)
                self.assertEqual(sum(r[0] for r in results), 40_000)
                actual = pa.unify_schemas([s for _, schemas in results for s in schemas],
                                          promote_options="permissive")
                self.assertEqual(actual.field("score").type, pa.float64())
                for reported in ray.get([a.schema.remote() for a in actors], timeout=30):
                    self.assertEqual(reported.field("score").type, pa.null())
                    with self.assertRaises((pa.ArrowInvalid, pa.ArrowNotImplementedError)):
                        pa.array([0.8], type=reported.field("score").type)
                self.assertEqual(pa.array([0.8], type=actual.field("score").type).to_pylist(), [0.8])
                print(f"push={push}: 40000 rows, shared stale null, actual double", flush=True)

    def test_cross_epoch_schema_width(self):
        for push in (False, True):
            with self.subTest(push=push):
                epoch = Epoch.remote()
                self.addCleanup(ray.kill, epoch)
                def transform(batch):
                    value = ray.get(epoch.get.remote())
                    n = 20_000
                    return pa.table({"score": pa.array(
                        [1 if value == 0 else 2**40]*n,
                        type=pa.int32() if value == 0 else pa.int64())})
                ds = ray.data.from_arrow([pa.table({"seed":[0]}), pa.table({"seed":[1]})]).map_batches(
                    transform, batch_format="pyarrow", batch_size=None,
                    compute=ray.data.TaskPoolStrategy(size=1))
                actor, = self.new_consumers(ds, push, 1)
                count, first = ray.get(actor.consume.remote(), timeout=90)
                self.assertEqual(count, 40_000)
                self.assertTrue(all(s.field("score").type == pa.int32() for s in first))
                self.assertEqual(ray.get(actor.schema.remote(), timeout=30).field("score").type,
                                 pa.int32())
                ray.get(epoch.set.remote(1), timeout=10)
                count, second = ray.get(actor.consume.remote(), timeout=90)
                self.assertEqual(count, 40_000)
                self.assertTrue(all(s.field("score").type == pa.int64() for s in second))
                reported = ray.get(actor.schema.remote(), timeout=30)
                self.assertEqual(reported.field("score").type, pa.int32())
                with self.assertRaises(pa.ArrowInvalid):
                    pa.array([2**40], type=reported.field("score").type)
                self.assertEqual(pa.array([2**40], type=pa.int64()).to_pylist(), [2**40])
                print(f"push={push}: 2 x 40000 rows, stale int32 across actual int64 epoch", flush=True)


if __name__ == "__main__":
    unittest.main()
