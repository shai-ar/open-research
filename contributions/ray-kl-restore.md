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
