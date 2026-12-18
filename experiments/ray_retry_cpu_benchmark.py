"""CPU-only comparison on SHA-verified Ray retry helper (no actual sleeps)."""
import argparse
import hashlib
import json
import logging
from pathlib import Path
import platform
import random
import statistics
import time
from types import ModuleType, SimpleNamespace
from urllib.request import urlopen

from ray_retry_cap import BLOB, OLD, NEW, URL

UPSTREAM_PROPOSAL = "min(2**i * random.uniform(0.8, 1.2), max_backoff_s)"


def load_source(path):
    if path:
        raw = Path(path).read_bytes()
    else:
        with urlopen(URL, timeout=20) as response:
            raw = response.read(100000)
    if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != BLOB:
        raise ValueError("Pinned blob mismatch")
    source = raw.decode()
    if source.count(OLD) != 1:
        raise ValueError("Unexpected baseline formula")
    return source


def run_trial(source, count, seed):
    module = ModuleType("retry_benchmark")
    exec(compile(source, URL, "exec"), module.__dict__)
    rng = random.Random(seed)
    module.random = SimpleNamespace(uniform=rng.uniform)
    module.logger = logging.getLogger("ray-retry-benchmark")
    module.logger.disabled = True
    sleeps = []
    module.time = SimpleNamespace(sleep=sleeps.append)

    def fail():
        raise RuntimeError("temporary")
    def workload(n):
        for _ in range(n):
            try:
                module.call_with_retry(fail, "benchmark", max_attempts=4, max_backoff_s=2)
            except RuntimeError:
                pass
            else:
                raise AssertionError("Expected failure")

    workload(100)
    sleeps.clear()
    rng.seed(seed)
    start = time.process_time_ns()
    wall = time.perf_counter_ns()
    workload(count)
    cpu = time.process_time_ns() - start
    wall = time.perf_counter_ns() - wall
    if len(sleeps) != count * 3:
        raise AssertionError("Retry count changed")
    return {"cpu_ns": cpu, "wall_ns": wall,
            "sleeps": len(sleeps), "cap_violations": sum(x > 2 for x in sleeps),
            "max_delay": max(sleeps), "mean_delay": statistics.fmean(sleeps)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", help="Local exact pinned retry.py; otherwise download")
    parser.add_argument("--count", type=int, default=4000)
    parser.add_argument("--repetitions", type=int, default=7)
    args = parser.parse_args()
    if args.count < 1 or args.repetitions < 1:
        parser.error("count and repetitions must be positive")
    source = load_source(args.source)
    variants = {"baseline": source, "post_jitter_clamp": source.replace(OLD, NEW),
                "upstream_69035_formula": source.replace(OLD, UPSTREAM_PROPOSAL)}
    trials = {name: [] for name in variants}
    # Rotate ordering to reduce systematic warm-up effects; same seeds per mode.
    names = list(variants)
    for rep in range(args.repetitions):
        order = names[rep % len(names):] + names[:rep % len(names)]
        for name in order:
            trials[name].append(run_trial(variants[name], args.count, 20261218 + rep))
    for name in names[1:]:
        assert all(t["cap_violations"] == 0 for t in trials[name])
    assert any(t["cap_violations"] > 0 for t in trials["baseline"])
    summary = {name: {"median_cpu_ns_per_call": statistics.median(
        t["cpu_ns"] / args.count for t in series),
        "cap_violations": sum(t["cap_violations"] for t in series),
        "max_delay": max(t["max_delay"] for t in series),
        "mean_delay": statistics.fmean(t["mean_delay"] for t in series)}
        for name, series in trials.items()}
    print(json.dumps({"source_blob": BLOB, "source_url": URL,
        "python": platform.python_version(), "platform": platform.platform(),
        "machine": platform.machine(), "count": args.count,
        "repetitions": args.repetitions, "seed_base": 20261218,
        "summary": summary, "trials": trials}, indent=2))


if __name__ == "__main__":
    main()
