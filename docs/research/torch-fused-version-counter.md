# Fused optimizer version-counter correctness on CPU

## Problem

PyTorch issue [#211156](https://github.com/pytorch/pytorch/issues/211156) reports that fused optimizer kernels mutate parameters without advancing their autograd version counters. If a graph retains a saved parameter for a later backward pass, the unfused path detects the in-place mutation and raises, while the fused path can silently compute a gradient using the updated parameter.

This matters in training code that deliberately retains a graph across an optimizer step (for example, some multi-loss or adversarial training schedules). A silent gradient change can invalidate training comparisons and checkpoint-selection evidence even when the optimizer step itself completes.

## Baseline and acceptance criteria

The baseline is the same deterministic 2×2 CPU computation with `fused=False`. It must increment the parameter version counter and reject the second backward pass with the standard in-place-modification error.

The candidate is `fused=True` for Adam, AdamW, SGD and Adagrad. On the pinned wheel, each must leave the parameter version counter unchanged, allow the second backward pass to complete, and produce an input gradient different from the reference value 2.0.

Acceptance is exact and fail-closed: PyTorch version `2.10.0+cpu`, embedded source revision `449b1768410104d3ed79d3bcfe4ba1d65c7f22c0`, four optimizer classes, and both fused/unfused controls. A different wheel or source revision requires a new recorded run rather than silently inheriting this result.

## Reproduction

Python 3.13 and the CPU wheel:

```bash
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.10.0
python experiments/torch_fused_version_counter.py
python -m unittest discover -s tests -p 'test_torch_fused_version_counter.py' -v
```

The script emits the exact wheel version, embedded source revision, Python/platform, per-optimizer parameter version deltas, second-backward error and observed gradient. It uses no model weights, network service, CUDA device or random inputs.

## Observed result

Independent execution in this environment on `2.10.0+cpu`, embedded revision `449b1768410104d3ed79d3bcfe4ba1d65c7f22c0`, reproduced the issue for all four optimizers:

| Optimizer | Unfused control | Fused path | Fused input gradient |
|---|---|---|---:|
| Adam | Version increments; second backward raises | Version delta 0; backward succeeds | approximately 1.0 |
| AdamW | Version increments; second backward raises | Version delta 0; backward succeeds | approximately 0.99 |
| SGD | Version increments; second backward raises | Version delta 0; backward succeeds | approximately -6.0 |
| Adagrad | Version increments; second backward raises | Version delta 0; backward succeeds | approximately 1.0 |

The reference input gradient is 2.0 in each case. The fused results therefore demonstrate a silent stale-graph gradient discrepancy, not merely a missing diagnostic.

## Source and prior art

The issue identifies the fused entry points `_fused_adam_`, `_fused_adamw_`, `_fused_sgd_` and `_fused_adagrad_`. Relevant source locations at the issue's main revision `1b40c6583d5c2a7c40dc6b90fe2921e03b2990e5` include:

- [Adam dispatch](https://github.com/pytorch/pytorch/blob/1b40c6583d5c2a7c40dc6b90fe2921e03b2990e5/torch/optim/adam.py)
- [Adagrad dispatch](https://github.com/pytorch/pytorch/blob/1b40c6583d5c2a7c40dc6b90fe2921e03b2990e5/torch/optim/adagrad.py)
- [Fused Adam CPU kernels](https://github.com/pytorch/pytorch/blob/1b40c6583d5c2a7c40dc6b90fe2921e03b2990e5/aten/src/ATen/native/FusedAdam.cpp)
- [Fused AdamW CUDA kernel](https://github.com/pytorch/pytorch/blob/1b40c6583d5c2a7c40dc6b90fe2921e03b2990e5/aten/src/ATen/native/cuda/FusedAdamWKernel.cu)

Related [PyTorch #210883](https://github.com/pytorch/pytorch/issues/210883) reports missing version-counter updates in foreach operations. It does not cover these fused optimizer entry points. This repository artifact is a CPU reproduction and does not propose or claim a PyTorch fix.

## Optimizer-state counter extension

A second pinned CPU probe initializes each optimizer state and then measures tensor version deltas across a subsequent update. For Adam and AdamW, `exp_avg` and `exp_avg_sq` remain at delta 0 in fused mode while the unfused controls advance by 1 and 2 respectively. Adagrad `sum` remains at 0 fused versus 1 unfused. SGD `momentum_buffer` remains at 0 fused versus 2 unfused. The scalar `step` counters for Adam, AdamW and Adagrad advance to 2 in both modes, providing a positive control that the observation is tensor-specific rather than a blanket inability to update state.

| Optimizer | State tensor | Unfused version delta | Fused version delta |
|---|---|---:|---:|
| Adam / AdamW | `exp_avg` | 1 | 0 |
| Adam / AdamW | `exp_avg_sq` | 2 | 0 |
| SGD | `momentum_buffer` | 2 | 0 |
| Adagrad | `sum` | 1 | 0 |

Reproduce the state extension with the same pinned environment and the existing commands above; `--json` includes `optimizer_state_results`. The regression suite adds explicit fused/unfused state checks and verifies the scalar step-counter positive control.

## Limitations and next validation

- CPU wheel only; CUDA and MPS kernels are not exercised.
- The experiment observes parameter and selected optimizer-state tensor version counters. It does not inspect gradient tensor counters or establish whether every backend-specific state mutation has the same behavior.
- A 2×2 retained-graph fixture establishes the correctness failure but says nothing about training throughput, convergence, or model quality.
- No source patch is proposed. A fix needs backend-specific mutation/version-counter review and tests for parameters, optimizer state and scaled gradients, followed by CUDA/MPS parity where available.

For enterprise training pipelines, the immediate operational control is to avoid reusing a saved autograd graph across a fused optimizer mutation until the supported backend behavior is corrected and verified. Do not treat successful backward completion as evidence of correct gradients.


## AMP overflow-skip control — 2026-12-26

A follow-up CPU probe initializes each fused optimizer, snapshots parameter and tensor-state values and version counters, then invokes `torch.amp.GradScaler("cpu")` with an infinite gradient. The scaler reduces its scale from 65536 to 32768 and skips the parameter update for all four optimizers. Parameter values, optimizer-state values, and parameter version counters remain unchanged.

The Adam and AdamW scalar `step` tensors nevertheless advance their internal version counters by two while retaining the same numeric value; SGD and Adagrad show no corresponding version delta in this fixture. This is a version-only side effect on the skipped path, not an optimizer-value update. The result is a narrow CPU observation that complements the upstream proposed found-inf guard; it does not establish a user-visible training error or imply the upstream patch is accepted.

The scoped script emits `found_inf_skip_results`; the regression suite checks unchanged values and the exact per-optimizer counter behavior. Reproduce with the pinned CPU commands above. CUDA/MPS parity and the proposed upstream implementation remain unverified.
