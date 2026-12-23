#!/usr/bin/env python3
"""CPU-only Ray Data read_numpy pickle-boundary regression check.

Uses harmless object-array strings only; it never creates or executes a pickle
payload. Run with ray[data]==2.61.0 on Python 3.11.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np
import ray


EXPECTED_RAY = "2.61.0"


def main() -> None:
    if ray.__version__ != EXPECTED_RAY:
        raise RuntimeError(
            f"expected ray=={EXPECTED_RAY}, found ray=={ray.__version__}"
        )

    results: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="ray-numpy-pickle-") as directory:
        root = Path(directory)
        numeric_path = root / "numeric.npy"
        object_path = root / "object-strings.npy"

        np.save(numeric_path, np.asarray([3, 5, 8], dtype=np.int64))
        np.save(
            object_path,
            np.asarray(["trusted-fixture-a", "trusted-fixture-b"], dtype=object),
            allow_pickle=True,
        )

        ray.init(num_cpus=2, include_dashboard=False, logging_level="ERROR")
        try:
            numeric_rows = ray.data.read_numpy(str(numeric_path)).take_all()
            numeric_values = sorted(int(row["data"]) for row in numeric_rows)
            assert numeric_values == [3, 5, 8], numeric_values
            results["numeric_default"] = "passed"

            # Both implicit and explicit safe defaults must reject object arrays.
            for label, dataset in (
                ("object_implicit_default", ray.data.read_numpy(str(object_path))),
                (
                    "object_explicit_false",
                    ray.data.read_numpy(str(object_path), allow_pickle=False),
                ),
            ):
                try:
                    dataset.take_all()
                except ValueError as exc:
                    assert "allow_pickle" in str(exc), repr(exc)
                    results[label] = "rejected"
                else:
                    raise AssertionError(f"{label}: object array was accepted")

            # Explicit opt-in is tested only against this locally generated,
            # trusted string fixture; no executable pickle payload is used.
            trusted_rows = ray.data.read_numpy(
                str(object_path), allow_pickle=True
            ).take_all()
            trusted_values = sorted(str(row["data"]) for row in trusted_rows)
            assert trusted_values == [
                "trusted-fixture-a",
                "trusted-fixture-b",
            ], trusted_values
            results["object_explicit_true_trusted_fixture"] = "passed"
        finally:
            ray.shutdown()

    print(
        json.dumps(
            {
                "ray": ray.__version__,
                "numpy": np.__version__,
                "results": results,
                "payload_execution": "not tested; no executable payload created",
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
