"""Actual Ray task generators and dataset failure accounting.

The candidate run overlays only two blob-verified Python modules inside the
ephemeral exact-base wheel installation. No upstream checkout is modified.
"""
import argparse
import hashlib
import importlib.util
import pickle
from pathlib import Path
import time
import unittest
from urllib.request import urlopen

import ray_metadata_failure as source

VARIANT = None


def digest(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def prepare(variant):
    package = Path(importlib.util.find_spec("ray").origin).parent.parent
    for name in ("physical_operator.py", "metadata_fetcher.py"):
        _, _, path, base = source.PINS[f"1-base-{name}"]
        destination = package / path.removeprefix("python/")
        if digest(destination.read_bytes()) != base:
            raise AssertionError(f"Exact base wheel source mismatch: {name}")
        if variant == "candidate":
            repo, rev, path, expected = source.PINS[f"1-candidate-{name}"]
            with urlopen(f"https://raw.githubusercontent.com/{repo}/{rev}/{path}", timeout=20) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000 or digest(raw) != expected:
                raise AssertionError(f"Candidate source mismatch: {name}")
            destination.write_bytes(raw)
            for pyc in destination.parent.glob(f"__pycache__/{destination.stem}.*.pyc"):
                pyc.unlink()
            print(f"Verified candidate overlay {name}: {expected}", flush=True)


class RealProducer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import ray
        if ray.__commit__ != source.BASE[1]:
            raise AssertionError("Ray wheel commit mismatch")
        print(f"Ray {ray.__version__} {ray.__commit__}, variant={VARIANT}", flush=True)
        ray.init(num_cpus=3, include_dashboard=False, log_to_driver=False)
        cls.addClassCleanup(ray.shutdown)

    def test_dataset_failure_accounting(self):
        import pandas as pd
        import ray
        ctx = ray.data.DataContext.get_current()
        ctx.max_errored_blocks = 1
        ctx.batch_to_block_arrow_format = False

        def encode(batch):
            if batch["id"][0] == 0:
                class LocalCategory:
                    pass
                return pd.DataFrame({"id": pd.Categorical([LocalCategory()])})
            return pd.DataFrame({"id": batch["id"]})

        dataset = ray.data.range(2, override_num_blocks=2).map_batches(
            encode, batch_size=1, max_retries=0)
        self.assertEqual(dataset.take_all(), [{"id": 1}])
        failures = dataset._get_stats_summary().extra_metrics["num_tasks_failed"]
        self.assertEqual(failures, 1 if VARIANT == "candidate" else 0)
        print(f"variant={VARIANT}, rows=1, failed tasks={failures}", flush=True)

    def test_real_generator_ordered_failure(self):
        if VARIANT != "candidate":
            # The base runtime reproduction above is the negative control;
            # some base generator timeouts hang the prefetch loop.
            self.skipTest("Base uses dataset negative control; generator timeout can hang")
        import ray
        import pyarrow as pa
        from ray.data.block import BlockAccessor, BlockMetadataWithSchema, TaskExecWorkerStats
        from ray.data._internal.execution.block_ref_counter import BlockRefCounter
        from ray.data._internal.execution.interfaces.physical_operator import DataOpTask, TaskPullRequest
        from ray.data._internal.execution.metadata_fetcher import InlineMetadataFetcher, ThreadedMetadataFetcher
        from ray.exceptions import RayTaskError, GetTimeoutError

        @ray.remote(max_retries=0)
        def pair_then_fail(error_type):
            block = pa.table({"value": [1]})
            yield block
            accessor = BlockAccessor.for_block(block)
            meta = accessor.get_metadata(task_exec_stats=TaskExecWorkerStats(task_wall_time_s=0.01))
            yield pickle.dumps(BlockMetadataWithSchema.from_metadata(meta, schema=accessor.schema()))
            yield pa.table({"value": [2]})
            raise error_type("producer stopped before metadata")

        for error_type in (ValueError, GetTimeoutError):
            for mode in ("inline", "threaded", "size-fallback"):
                with self.subTest(error=error_type.__name__, mode=mode):
                    gen = pair_then_fail.remote(error_type)
                    events, failures = [], []
                    task = DataOpTask(0, gen, BlockRefCounter(), "actual-producer",
                        output_ready_callback=lambda bundle: events.append(("block", bundle.size_bytes())),
                        task_done_callback=lambda error, *_: events.append(("done", error)))
                    if mode == "inline":
                        fetcher = InlineMetadataFetcher()
                    elif mode == "threaded":
                        fetcher = ThreadedMetadataFetcher(get_object_locations=lambda refs:
                            {ref: {"object_size": 1} for ref in refs})
                    else:
                        fetcher = ThreadedMetadataFetcher(get_object_locations=lambda refs: {})
                    fetcher.start()
                    try:
                        deadline = time.monotonic() + 20
                        while not failures and time.monotonic() < deadline:
                            try:
                                task.on_data_ready(max_to_read=TaskPullRequest.inf(), metadata_fetcher=fetcher)
                            except RayTaskError as error:
                                failures.append((task, error))
                            fetcher.submit("actual", [task])
                            failures.extend(fetcher.emit_ready())
                            failures.extend(fetcher.fire_done_callbacks())
                            time.sleep(0.01)
                        self.assertEqual(len(failures), 1)
                        failed_task, error = failures[0]
                        self.assertIs(failed_task, task)
                        self.assertIsInstance(error, (RayTaskError,))
                        self.assertIsInstance(error, error_type)
                        self.assertIn("producer stopped before metadata", str(error))
                        self.assertTrue(task.has_finished)
                        self.assertEqual([kind for kind, _ in events], ["block", "done"])
                        self.assertGreater(events[0][1], 0)
                        self.assertIs(events[1][1], error)
                        self.assertFalse(fetcher.emit_ready())
                        self.assertFalse(fetcher.fire_done_callbacks())
                        print(f"{mode} {error_type.__name__}: valid block then one failure", flush=True)
                    finally:
                        fetcher.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=("base", "candidate"), required=True)
    args, unittest_args = parser.parse_known_args()
    VARIANT = args.variant
    prepare(VARIANT)
    unittest.main(argv=[__file__, *unittest_args])
