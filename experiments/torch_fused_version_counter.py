"""Reproduce missing autograd version-counter updates in fused optimizers.

Pinned to the CPU PyTorch 2.10.0 wheel and its embedded source revision.
This is a regression reproducer, not a fix or a benchmark.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
from typing import Any

import torch

EXPECTED_TORCH_VERSION = "2.10.0+cpu"
EXPECTED_TORCH_GIT = "449b1768410104d3ed79d3bcfe4ba1d65c7f22c0"
EXPECTED_GRADIENT = 2.0
OPTIMIZERS = {
    "Adam": torch.optim.Adam,
    "AdamW": torch.optim.AdamW,
    "SGD": torch.optim.SGD,
    "Adagrad": torch.optim.Adagrad,
}


def verify_environment() -> None:
    if torch.__version__ != EXPECTED_TORCH_VERSION:
        raise RuntimeError(
            f"expected torch {EXPECTED_TORCH_VERSION}, got {torch.__version__}"
        )
    if torch.version.git_version != EXPECTED_TORCH_GIT:
        raise RuntimeError(
            f"expected PyTorch source revision {EXPECTED_TORCH_GIT}, "
            f"got {torch.version.git_version}"
        )


def run_case(optimizer_name: str, fused: bool) -> dict[str, Any]:
    optimizer_class = OPTIMIZERS[optimizer_name]
    x = torch.ones((2, 2), requires_grad=True)
    weight = torch.nn.Parameter(torch.ones((2, 2)))
    kwargs: dict[str, Any] = {"lr": 0.5, "fused": fused}
    if optimizer_name == "SGD":
        kwargs["momentum"] = 0.9
    optimizer = optimizer_class([weight], **kwargs)

    output = x @ weight
    first_loss = output.pow(2).sum()
    second_loss = output.sum()
    first_loss.backward(retain_graph=True)
    x.grad = None

    version_before = weight._version
    optimizer.step()
    version_after = weight._version

    error = None
    observed_gradient = None
    try:
        second_loss.backward()
        observed_gradient = x.grad.detach().tolist()
    except RuntimeError as exc:
        error = str(exc)

    max_abs_error = None
    if observed_gradient is not None:
        max_abs_error = max(
            abs(value - EXPECTED_GRADIENT)
            for row in observed_gradient
            for value in row
        )

    return {
        "optimizer": optimizer_name,
        "fused": fused,
        "parameter_version_before": version_before,
        "parameter_version_after": version_after,
        "parameter_version_delta": version_after - version_before,
        "second_backward_error": error,
        "observed_input_gradient": observed_gradient,
        "expected_input_gradient": EXPECTED_GRADIENT,
        "max_abs_gradient_error": max_abs_error,
    }



def run_state_counter_case(optimizer_name: str, fused: bool) -> dict[str, Any]:
    """Measure optimizer-state version deltas across an initialized second step."""
    optimizer_class = OPTIMIZERS[optimizer_name]
    weight = torch.nn.Parameter(torch.ones((2, 2)))
    kwargs: dict[str, Any] = {"lr": 0.5, "fused": fused}
    if optimizer_name == "SGD":
        kwargs["momentum"] = 0.9
    optimizer = optimizer_class([weight], **kwargs)

    def step() -> None:
        optimizer.zero_grad(set_to_none=True)
        weight.square().sum().backward()
        optimizer.step()

    step()  # Initialize lazily-created state tensors.
    before = {
        key: value._version
        for key, value in optimizer.state[weight].items()
        if isinstance(value, torch.Tensor) and key != "step"
    }
    step()
    after = {
        key: value._version
        for key, value in optimizer.state[weight].items()
        if isinstance(value, torch.Tensor) and key != "step"
    }
    return {
        "optimizer": optimizer_name,
        "fused": fused,
        "state_version_deltas": {
            key: after[key] - before[key] for key in sorted(before)
        },
        "step_counter": (
            int(optimizer.state[weight]["step"].item())
            if "step" in optimizer.state[weight] else None
        ),
    }


def run_experiment() -> dict[str, Any]:
    verify_environment()
    results = [
        run_case(name, fused)
        for name in OPTIMIZERS
        for fused in (False, True)
    ]
    return {
        "torch_version": torch.__version__,
        "torch_git_version": torch.version.git_version,
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "device": "cpu",
        "results": results,
        "optimizer_state_results": [
            run_state_counter_case(name, fused)
            for name in OPTIMIZERS
            for fused in (False, True)
        ],
        "scope": (
            "parameter version-counter and retained-graph reproduction only; "
            "no CUDA/MPS, optimizer-state counter, throughput, or fix claim"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit compact JSON")
    args = parser.parse_args()
    report = run_experiment()
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
