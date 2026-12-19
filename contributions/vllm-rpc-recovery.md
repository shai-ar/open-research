# vLLM #73745 — recovery after failed collective RPCs

[Issue #73745](https://github.com/vllm-project/vllm/issues/73745) overlaps active [PR #73901](https://github.com/vllm-project/vllm/pull/73901). The independent comparative test executes the actual `collective_rpc` and `FutureWrapper` bodies from pinned base 7b554c02b64f8fa30ea0c8311e09c9b193778a6b and existing candidate 51e4afb597671bcfa50dd5d8bb73cd4f56b93bca, with blob verification. The candidate's three new queue-drain methods are included unchanged.

A deterministic two-rank bounded queue fixture raises instead of blocking on full enqueue. This avoids an actual deadlock during CPU testing but does not model shared-memory occupancy or timing in real IPC.

- Base: ten failed calls leave ten unread rank-1 replies; next broadcast encounters the simulated full queue.
- Existing candidate: 25 consecutive failures leave at most one unread reply, followed by a successful two-rank call and empty queues.
- Nonblocking poll drains a delayed stale reply while preserving newer rank responses.
- Unique-rank successful RPC still returns a single rank result.

Four tests passed on CPython 3.12.16 on 2026-12-18; [raw transcript](../experiments/results/vllm-rpc-recovery-2026-12-18.txt). Run `python3 experiments/vllm_rpc_recovery.py -v`; offline supply the two named verified source files via `--source-dir`.

Real worker processes, IPC, fault-tolerance aggregation, real scheduling delays, and model inference remain unverified. No competing upstream patch, runtime deployment, or upstream writes.


### Actual rank-process IPC (2026-12-19)
[Run 50522536595](https://github.com/shai-ar/open-research/actions/runs/50522536595) passed three additional real spawned rank-process cases plus four original boundary cases. The exact upstream FutureWrapper and executor methods exchanged messages with independent worker processes using OS pipes and a process-shared bounded semaphore. Baseline exhausted four-slot IPC capacity; candidate handled 25 consecutive rejected RPCs, then both-rank and unique-rank success, and recovered a deliberately delayed abandoned rank reply during nonblocking polling. Local and hosted tests passed. This is actual CPU IPC but uses an independent bounded adapter, not vLLM native shared-memory MessageQueue, GPU worker aggregation or model inference. Active upstream PR preserved; internal comparative artifact only.
