"""Bounded-queue comparison of vLLM #73901; actual RPC and future control flow."""
from __future__ import annotations

import argparse
import ast
from collections import deque
from concurrent.futures import Future, InvalidStateError
from contextlib import suppress
from enum import Enum
import hashlib
from pathlib import Path
import time
from types import SimpleNamespace
import unittest
from urllib.request import urlopen

PATH = "vllm/v1/executor/multiproc_executor.py"
PINS = {
    "3-base-multiproc_executor.py": ("vllm-project/vllm", "7b554c02b64f8fa30ea0c8311e09c9b193778a6b", "9dc7769bf1ed6f00a487b26d2c2d2ec736438ba5"),
    "3-candidate-multiproc_executor.py": ("chl170730/vllm", "51e4afb597671bcfa50dd5d8bb73cd4f56b93bca", "99eaa478b2d5eb6bbcd11aaeb00835a03b8f4d6c"),
}
SOURCE_DIR = None


def source(name):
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


class Status(Enum):
    SUCCESS = 1
    FAILURE = 2
    FAILURE_WITH_KV_OUTPUT = 3


class ResponseQueue:
    def __init__(self):
        self.items = deque()
        self.capacity = 10

    def readable(self):
        return bool(self.items)

    def dequeue(self, timeout=None):
        if not self.items:
            raise TimeoutError("no response")
        return self.items.popleft()

    def spin_until_readable(self, pending, deadline):
        pass


class ExecutorFixture:
    def __init__(self):
        self.is_failed = False
        self._next_rpc_id = 0
        self._unread_reply_ids = {}
        self.futures_queue = deque()
        self.response_mqs = [ResponseQueue(), ResponseQueue()]
        self.vllm_config = SimpleNamespace(parallel_config=SimpleNamespace(enable_fault_tolerance=False))
        self.rpc_broadcast_mq = SimpleNamespace(enqueue=self.broadcast)

    def broadcast(self, req):
        call_id, method, _, _, output_rank = req
        ranks = list(range(2)) if output_rank is None else [output_rank]
        if any(len(self.response_mqs[r].items) >= self.response_mqs[r].capacity for r in ranks):
            # Real IPC would block; this deterministic boundary fails fast
            # rather than hanging the local reproduction.
            raise TimeoutError("bounded response queue full")
        for r in ranks:
            value = "reject" if method == "reject" else r
            status = Status.FAILURE if method == "reject" else Status.SUCCESS
            self.response_mqs[r].items.append((call_id, status, value))


def load_executor(name, patched):
    tree = source(name)
    futures = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "FutureWrapper")
    executor = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "MultiprocExecutor")
    names = {"collective_rpc"}
    if patched:
        names.update({"_dequeue_reply", "_drain_unread_replies", "_wait_for_reply"})
    methods = [n for n in executor.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if len(methods) != len(names):
        raise ValueError("unexpected upstream method set")
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    env = {"Future": Future, "InvalidStateError": InvalidStateError, "suppress": suppress,
           "time": time, "WorkerProc": SimpleNamespace(ResponseStatus=Status),
           "KVConnectorOutput": type("KVConnectorOutput", (), {}),
           "_UNREAD_REPLY_POLL_S": 0.01}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[future, futures, *methods], type_ignores=[])),
                 "<verified upstream AST>", "exec"), env)
    return type("ActualRPCMethods", (ExecutorFixture,), {n: env[n] for n in names})()


class RecoveryContract(unittest.TestCase):
    def test_baseline_exhausts_bounded_queue(self):
        e = load_executor("3-base-multiproc_executor.py", False)
        for _ in range(10):
            with self.assertRaisesRegex(RuntimeError, "reject"):
                e.collective_rpc("reject", timeout=1)
        self.assertEqual(len(e.response_mqs[1].items), 10)
        with self.assertRaisesRegex(TimeoutError, "bounded response queue full"):
            e.collective_rpc("rank", timeout=1)

    def test_candidate_repeated_rejection_then_success(self):
        e = load_executor("3-candidate-multiproc_executor.py", True)
        for _ in range(25):
            with self.assertRaisesRegex(RuntimeError, "reject"):
                e.collective_rpc("reject", timeout=1)
            self.assertLessEqual(len(e.response_mqs[1].items), 1)
        self.assertEqual(e.collective_rpc("rank", timeout=1), [0, 1])
        self.assertEqual(e._unread_reply_ids, {})
        self.assertTrue(all(not mq.items for mq in e.response_mqs))

    def test_candidate_nonblocking_poll_preserves_newer_replies(self):
        e = load_executor("3-candidate-multiproc_executor.py", True)
        with self.assertRaisesRegex(RuntimeError, "reject"):
            e.collective_rpc("reject", timeout=1)
        # Simulate the abandoned rank reply not being available at enqueue.
        late = e.response_mqs[1].items.popleft()
        future = e.collective_rpc("rank", timeout=1, non_block=True)
        e.response_mqs[1].items.appendleft(late)
        self.assertTrue(future.poll())
        self.assertEqual(future.result(), [0, 1])
        self.assertEqual(e._unread_reply_ids, {})

    def test_unique_rank_success(self):
        e = load_executor("3-candidate-multiproc_executor.py", True)
        self.assertEqual(e.collective_rpc("rank", timeout=1, unique_reply_rank=1), 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
