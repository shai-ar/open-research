import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from experiments.compare_ray_metrics_runs import compare_runs


def write_run(root: Path, version: str, samples: int, jobs: int = 2):
    directory = root / f"ray-{version}"
    directory.mkdir(parents=True)
    snapshots = []
    for label, count in (("baseline", 1), ("after-job-001", samples), ("after-idle", samples)):
        payload = (
            "# TYPE ray_tasks_total counter\n"
            + "".join(f'ray_tasks_total{{node="n{i}"}} {i}\n' for i in range(count))
        ).encode()
        filename = f"{label}.prom"
        (directory / filename).write_bytes(payload)
        snapshots.append({
            "label": label,
            "file": filename,
            "bytes": len(payload),
            "sample_lines": count,
            "sha256": hashlib.sha256(payload).hexdigest(),
        })
    metadata = {
        "ray_version": version,
        "ray_commit": "a" * 40,
        "cardinality_level": "recommended",
        "jobs": jobs,
        "idle_seconds": 1,
        "max_snapshot_bytes": 1024,
        "snapshots": snapshots,
    }
    (directory / "run.json").write_text(json.dumps(metadata), encoding="utf-8")


def attach_fresh_control(root: Path, version: str, samples: int):
    directory = root / f"ray-{version}" / "fresh-cluster-control"
    directory.mkdir(parents=True)
    snapshots = []
    for label, count in (("baseline", 1), ("after-job-001", samples), ("after-idle", samples)):
        payload = (
            "# TYPE ray_tasks_total counter\n"
            + "".join(f'ray_tasks_total{{node="fresh-{i}"}} {i}\n' for i in range(count))
        ).encode()
        filename = f"{label}.prom"
        (directory / filename).write_bytes(payload)
        snapshots.append({
            "label": label,
            "file": filename,
            "bytes": len(payload),
            "sample_lines": count,
            "sha256": hashlib.sha256(payload).hexdigest(),
        })
    metadata = {
        "ray_version": version,
        "ray_commit": "b" * 40,
        "cardinality_level": "recommended",
        "jobs": 1,
        "idle_seconds": 1,
        "max_snapshot_bytes": 1024,
        "snapshots": snapshots,
    }
    (directory / "run.json").write_text(json.dumps(metadata), encoding="utf-8")
    parent_path = root / f"ray-{version}" / "run.json"
    parent = json.loads(parent_path.read_text(encoding="utf-8"))
    parent["fresh_cluster_control"] = {
        "status": "success",
        "run_file": "fresh-cluster-control/run.json",
        "snapshots": snapshots,
    }
    parent_path.write_text(json.dumps(parent), encoding="utf-8")


class RayMetricsComparisonTests(unittest.TestCase):
    def test_compares_matched_versions_and_retains_limitations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_run(root, "2.53.0", 3)
            write_run(root, "2.61.0", 5)
            report = compare_runs(root)
        self.assertEqual(report["method"]["versions"], ["2.53.0", "2.61.0"])
        self.assertEqual(report["snapshot_comparisons"][1]["delta_2_61_minus_2_53"]["unique_series"], 2)
        self.assertTrue(any("process-memory" in item for item in report["limitations"]))

    def test_compares_fresh_cluster_controls_without_counting_them_as_primary_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_run(root, "2.53.0", 3)
            write_run(root, "2.61.0", 5)
            attach_fresh_control(root, "2.53.0", 2)
            attach_fresh_control(root, "2.61.0", 4)
            report = compare_runs(root)
        self.assertEqual(len(report["fresh_cluster_control_comparisons"]), 3)
        self.assertEqual(
            report["fresh_cluster_control_comparisons"][1]["delta_2_61_minus_2_53"]["unique_series"],
            2,
        )
        self.assertEqual(report["method"]["fresh_cluster_control"], "one job in a separate cluster per version")

    def test_rejects_control_missing_from_one_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_run(root, "2.53.0", 3)
            write_run(root, "2.61.0", 5)
            attach_fresh_control(root, "2.53.0", 2)
            with self.assertRaisesRegex(ValueError, "must be present for both"):
                compare_runs(root)

    def test_rejects_modified_raw_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_run(root, "2.53.0", 3)
            write_run(root, "2.61.0", 5)
            (root / "ray-2.53.0" / "baseline.prom").write_text("tampered", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                compare_runs(root)

    def test_rejects_unmatched_workload_parameters(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_run(root, "2.53.0", 3, jobs=2)
            write_run(root, "2.61.0", 5, jobs=3)
            with self.assertRaisesRegex(ValueError, "not matched"):
                compare_runs(root)

    def test_rejects_missing_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_run(root, "2.61.0", 5)
            with self.assertRaisesRegex(ValueError, "expected exactly one run"):
                compare_runs(root)


if __name__ == "__main__":
    unittest.main()
