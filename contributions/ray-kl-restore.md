# Ray #68958 — adaptive KL coefficient checkpoint restore

[Issue #68958](https://github.com/ray-project/ray/issues/68958) overlaps [PR #68976](https://github.com/ray-project/ray/pull/68976). This comparative study executes the actual base Learner state methods and Checkpointable component-filter methods, plus the existing proposal's PPO/APPO overrides, extracted from blob-verified immutable sources. The base algorithm classes are confirmed not to override those methods. Modules, optimizer, metrics, and tensor conversion are controlled scalar fixtures.

| Scenario | Baseline | Existing candidate |
|---|---|---|
| Adapted 0.0625, state round trip | Resets to 1.0 | Restores 0.0625 |
| Component inclusion/exclusion | No KL component | KL component included/excluded as requested |
| Old state, missing coefficient | Default retained | Default retained |
| Unknown restored module | Not applicable | Skipped |

Three tests (covering both PPO and APPO) passed on CPython 3.12.16 on 2026-12-18; [raw transcript](../experiments/results/ray-kl-restore-2026-12-18.txt). Run `python3 experiments/ray_kl_restore.py -v`; offline supply the six named source files through `--source-dir`. Source pins include base 06565464ef203818cebf05d1cba349473d38d015 and candidate 2f5afc51179acfbc69d39ba0138b19719e803e09.

This is a state boundary round trip using JSON, not Ray's real disk checkpoint, PyTorch tensors, optimizer training, APPO concurrency, or full learner restore. Those remain runtime gates. Do not duplicate the active upstream PR; maintain contributor and maintainer coordination. No upstream writes.


### Actual CPU learner checkpoint (2026-12-19)
[Run 50522933878](https://github.com/shai-ar/open-research/actions/runs/50522933878) passed actual local Ray 3.0.0.dev0 at base 06565464ef203818cebf05d1cba349473d38d015, Torch 2.9.1+cpu, Gymnasium 1.2.2, Python 3.11.18. Verified both original learner source blobs and candidate method pins; real CartPole observation/action spaces, constructed PPO and APPO Torch learners, actual Ray Checkpointable disk save and restore. Baseline restored initial PPO 0.2 / APPO 1.0; candidate restored adapted 0.0625 for both, plus component filters. No full training run, multi-node actor recovery or async training-state equivalence claimed. This is an internal comparison of the existing upstream proposal, not a competing submission. Commands and direct pins are in the runtime workflow.
