"""Run exact candidate lineage unit tests and a real isolated Core node-loss probe.

Ray Data executor routing is tested with upstream mocks; Core reconstruction
and unrecoverable loss are tested separately against two real local nodes.
"""
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import urlopen

import ray_metadata_failure as source
from ray_metadata_runtime import digest

TEST_PATH = "python/ray/data/tests/unit/test_lineage_reconstruction_executor.py"
TEST_BLOB = "244f7d913f4d6ab484f0d6b1c27f34608d75b743"


def lineage_units():
    repo, rev = source.PATCH
    with urlopen(f"https://raw.githubusercontent.com/{repo}/{rev}/{TEST_PATH}", timeout=20) as r:
        raw = r.read(2_000_001)
    if len(raw) > 2_000_000 or hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() != TEST_BLOB:
        raise AssertionError("upstream lineage test blob mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "test_lineage_reconstruction_executor.py"
        path.write_bytes(raw)
        print(f"Verified upstream lineage unit source {rev} / {TEST_BLOB}", flush=True)
        subprocess.run([sys.executable, "-m", "pytest", "-v", str(path)], cwd=tmp,
                       check=True, timeout=120, env=dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'))


def real_core_loss():
    import ray
    from ray.cluster_utils import Cluster
    from ray.exceptions import ObjectLostError
    from ray.experimental import get_object_locations

    assert ray.__commit__ == source.BASE[1]
    memory = 100 * 1024 * 1024
    cluster = Cluster()
    try:
        cluster.add_node(num_cpus=0, object_store_memory=memory, include_dashboard=False)
        worker = cluster.add_node(num_cpus=2, object_store_memory=memory,
                                  resources={"lineage_probe": 1})
        ray.init(address=cluster.address, log_to_driver=False)

        @ray.remote(resources={"lineage_probe": 1})
        def produce():
            # Large enough to reside in the worker's object store, not inline.
            return (ray.get_runtime_context().get_node_id(), b"x" * (2 * 1024 * 1024))

        reconstructible = produce.options(max_retries=2).remote()
        unreconstructible = produce.options(max_retries=0).remote()
        refs = [reconstructible, unreconstructible]
        ready, pending = ray.wait(refs, num_returns=2, timeout=30, fetch_local=False)
        assert not pending and set(ready) == set(refs)
        worker_infos = [n for n in ray.nodes() if n["Alive"] and
                        n["Resources"].get("lineage_probe") == 1]
        assert len(worker_infos) == 1
        victim = worker_infos[0]["NodeID"]
        locations = get_object_locations(refs)
        assert all(locations[ref]["node_ids"] == [victim] for ref in refs), locations
        cluster.remove_node(worker, allow_graceful=False)
        cluster.add_node(num_cpus=2, object_store_memory=memory,
                         resources={"lineage_probe": 1})
        origin, value = ray.get(reconstructible, timeout=60)
        assert origin != victim and value == b"x" * (2 * 1024 * 1024)
        print(f"Core reconstructed 2 MiB on distinct replacement node: {victim} -> {origin}", flush=True)
        try:
            ray.get(unreconstructible, timeout=60)
        except ObjectLostError as error:
            print(f"Core non-retriable output surfaced real {type(error).__name__}", flush=True)
        else:
            raise AssertionError("non-retriable lost output unexpectedly returned")
    finally:
        ray.shutdown()
        cluster.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=("base", "candidate"), required=True)
    parser.add_argument("--core-loss", action="store_true")
    args = parser.parse_args()
    if args.core_loss:
        # Core is unchanged by the two-module Ray Data overlay.
        real_core_loss()
    else:
        package = Path(importlib.util.find_spec("ray").origin).parent.parent
        for name in ("physical_operator.py", "metadata_fetcher.py"):
            _, _, path, expected = source.PINS[f"1-{args.variant}-{name}"]
            actual = digest((package / path.removeprefix("python/")).read_bytes())
            assert actual == expected, f"prepared {args.variant} source mismatch: {name}"
        lineage_units()
