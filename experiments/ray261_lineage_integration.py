"""Run pinned upstream Ray Data lineage fault-injection tests against Ray 2.61.0.

The upstream tests inject ObjectLostError at the DataOpTask output-read boundary.
They exercise Data-managed replay, not physical worker death or production recovery.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import ray
import ray.data

EXPECTED_RAY_VERSION = "2.61.0"
EXPECTED_RAY_COMMIT = "57eb4449db0fd947ffd304817e4e063bcf7adeb3"
EXPECTED_TEST_BLOB = "a3651eac4ca306bad28b72e8a240da67b83db46a"


def git(source: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(source), *args], text=True, stderr=subprocess.STDOUT
    ).strip()


def under(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    args = parser.parse_args()
    source = args.source_dir.resolve()
    ray_source = source / "python" / "ray"
    test_file = ray_source / "data" / "tests" / "test_lineage_reconstruction.py"
    if not test_file.is_file():
        raise SystemExit(f"upstream test file missing: {test_file}")

    source_commit = git(source, "rev-parse", "HEAD")
    test_blob = git(source, "rev-parse", f"HEAD:{test_file.relative_to(source)}")
    if source_commit != EXPECTED_RAY_COMMIT:
        raise SystemExit(f"Ray source commit mismatch: {source_commit}")
    if test_blob != EXPECTED_TEST_BLOB:
        raise SystemExit(f"upstream test blob mismatch: {test_blob}")
    if ray.__version__ != EXPECTED_RAY_VERSION or ray.__commit__ != EXPECTED_RAY_COMMIT:
        raise SystemExit(
            f"installed Ray mismatch: {ray.__version__} {ray.__commit__}"
        )

    installed_ray = Path(ray.__file__).resolve()
    installed_data = Path(ray.data.__file__).resolve()
    if under(installed_ray, ray_source) or under(installed_data, ray_source):
        raise SystemExit("source checkout shadowed the installed release wheel")

    # Keep the release wheel's implementation first on each package path while
    # exposing only the upstream test/fixture packages from the immutable source.
    ray.__path__.append(str(ray_source))
    ray.data.__path__.append(str(ray_source / "data"))

    expected_sources = {
        "ray.tests.conftest": ray_source / "tests" / "conftest.py",
        "ray.data.tests.conftest": ray_source / "data" / "tests" / "conftest.py",
    }
    resolved = {}
    for module, expected in expected_sources.items():
        spec = importlib.util.find_spec(module)
        if spec is None or spec.origin is None:
            raise SystemExit(f"cannot resolve upstream fixture module: {module}")
        actual = Path(spec.origin).resolve()
        if actual != expected.resolve():
            raise SystemExit(f"fixture source mismatch for {module}: {actual}")
        resolved[module] = str(actual)

    report = {
        "ray_version": ray.__version__,
        "ray_commit": ray.__commit__,
        "source_commit": source_commit,
        "test_blob": test_blob,
        "installed_ray": str(installed_ray),
        "installed_data": str(installed_data),
        "fixture_sources": resolved,
        "test_file": str(test_file),
    }
    print(json.dumps(report, sort_keys=True), flush=True)

    import pytest

    return int(
        pytest.main(
            [
                str(test_file),
                "-q",
                "--disable-warnings",
                "--maxfail=1",
                "-k",
                "test_flag_off_disables_data_lineage_reconstruction or "
                "test_iter_batches_reconstruction_matches_baseline or "
                "test_two_losses_under_one_seed_match_baseline or "
                "test_preserve_order_disables_reconstruction or "
                "test_unsupported_plan_disables_reconstruction or "
                "test_lost_child_reconstructs_across_graph_shapes",
            ]
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
