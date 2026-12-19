"""Actual spawned CPU rank processes and bounded pipe-backed replies.

Execute the blob-verified upstream RPC/FutureWrapper methods; the IPC adapter
is deliberately not vLLM's shared-memory MessageQueue or GPU worker runtime.
"""
import argparse
import multiprocessing as mp
from pathlib import Path
import time
from types import SimpleNamespace
import unittest

import vllm_rpc_recovery as source

CAPACITY = 4


def worker(rank, request, response, ack, slots, gate):
    while True:
        work = request.recv()
        if work is None:
            return
        call_id, method, _, _, _ = work
        if rank == 1 and method == "reject-late":
            if not gate.wait(5):
                ack.send(("timeout", call_id))
                continue
        if not slots.acquire(timeout=0.5):
            ack.send(("full", call_id))
            continue
        status = source.Status.FAILURE if method.startswith("reject") else source.Status.SUCCESS
        response.send((call_id, status, "reject" if status == source.Status.FAILURE else rank))
        ack.send(("sent", call_id))


class ResponsePipe:
    """A real OS pipe plus process-shared semaphore limiting unread replies."""
    def __init__(self, recv, slots):
        self.recv = recv
        self.slots = slots

    def readable(self):
        return self.recv.poll(0)

    def dequeue(self, timeout=None):
        # Even callers without a deadline cannot hang the test indefinitely.
        if not self.recv.poll(5 if timeout is None else max(timeout, 0)):
            raise TimeoutError("no response")
        reply = self.recv.recv()
        self.slots.release()
        return reply

    def spin_until_readable(self, pending, deadline):
        while not pending and time.monotonic() < deadline:
            if self.recv.poll(min(0.01, max(0, deadline - time.monotonic()))):
                break


class RankCluster:
    def __init__(self, patched):
        pin = "3-candidate-multiproc_executor.py" if patched else "3-base-multiproc_executor.py"
        self.executor = source.load_executor(pin, patched)
        ctx = mp.get_context("spawn")
        self.gate = ctx.Event()
        self.peers = []
        self.pending = [[], []]
        queues = []
        try:
            for rank in range(2):
                req_read, req_write = ctx.Pipe(duplex=False)
                resp_read, resp_write = ctx.Pipe(duplex=False)
                ack_read, ack_write = ctx.Pipe(duplex=False)
                slots = ctx.BoundedSemaphore(CAPACITY)
                proc = ctx.Process(target=worker,
                    args=(rank, req_read, resp_write, ack_write, slots, self.gate))
                proc.start()
                self.peers.append((proc, req_write, resp_read, ack_read))
                for conn in (req_read, resp_write, ack_write):
                    conn.close()
                queues.append(ResponsePipe(resp_read, slots))
        except BaseException:
            self.close()
            raise
        self.executor.response_mqs = queues
        self.executor.rpc_broadcast_mq = SimpleNamespace(enqueue=self.broadcast)

    def acknowledge(self, rank):
        while self.pending[rank]:
            call_id = self.pending[rank].pop(0)
            ack = self.peers[rank][3]
            if not ack.poll(3):
                raise TimeoutError("rank acknowledgement timed out")
            status, received = ack.recv()
            if received != call_id:
                raise AssertionError("request acknowledgement order changed")
            if status != "sent":
                raise TimeoutError("bounded IPC response queue full" if status == "full" else status)

    def broadcast(self, req):
        call_id, method, _, _, output_rank = req
        ranks = range(2) if output_rank is None else (output_rank,)
        for rank in ranks:
            self.peers[rank][1].send(req)
            self.pending[rank].append(call_id)
        for rank in ranks:
            # Permit real late rank replies to remain pending until released.
            if rank == 1 and (method == "reject-late" or len(self.pending[rank]) > 1):
                continue
            self.acknowledge(rank)

    def close(self):
        self.gate.set()
        for proc, req, _, _ in self.peers:
            if proc.is_alive():
                try:
                    req.send(None)
                except (BrokenPipeError, OSError):
                    pass
        for proc, *conns in self.peers:
            proc.join(2)
            if proc.is_alive():
                proc.terminate()
                proc.join(2)
            if proc.is_alive():
                proc.kill()
                proc.join(2)
            for conn in conns:
                conn.close()
            proc.close()


class IPCRegression(unittest.TestCase):
    def cluster(self, patched):
        cluster = RankCluster(patched)
        self.addCleanup(cluster.close)
        return cluster

    def test_base_exhausts_real_ipc_capacity(self):
        e = self.cluster(False).executor
        for _ in range(CAPACITY):
            with self.assertRaisesRegex(RuntimeError, "reject"):
                e.collective_rpc("reject", timeout=2)
        with self.assertRaisesRegex(TimeoutError, "bounded IPC response queue full"):
            e.collective_rpc("rank", timeout=2)

    def test_candidate_repeated_failures_and_unique_rank(self):
        e = self.cluster(True).executor
        for _ in range(25):
            with self.assertRaisesRegex(RuntimeError, "reject"):
                e.collective_rpc("reject", timeout=2)
        self.assertEqual(e.collective_rpc("rank", timeout=2), [0, 1])
        self.assertEqual(e.collective_rpc("rank", timeout=2, unique_reply_rank=1), 1)
        self.assertEqual(e._unread_reply_ids, {})
        self.assertTrue(all(not mq.readable() for mq in e.response_mqs))

    def test_candidate_late_reply_and_poll(self):
        c = self.cluster(True)
        e = c.executor
        with self.assertRaisesRegex(RuntimeError, "reject"):
            e.collective_rpc("reject-late", timeout=2)
        self.assertFalse(e.response_mqs[1].readable())
        future = e.collective_rpc("rank", timeout=4, non_block=True)
        self.assertFalse(future.poll())
        c.gate.set()
        deadline = time.monotonic() + 3
        while not future.poll() and time.monotonic() < deadline:
            future.wait_briefly([], deadline)
        self.assertTrue(future.poll(), "future did not finish within bounded deadline")
        self.assertEqual(future.result(), [0, 1])
        c.acknowledge(1)
        self.assertEqual(e._unread_reply_ids, {})
        self.assertTrue(all(not mq.readable() for mq in e.response_mqs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path)
    args, unittest_args = parser.parse_known_args()
    source.SOURCE_DIR = args.source_dir
    unittest.main(argv=[__file__, *unittest_args])
