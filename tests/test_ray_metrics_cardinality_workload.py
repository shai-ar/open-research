import hashlib
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from experiments.ray_metrics_cardinality_workload import (
    CARDINALITY_LEVELS,
    configure_cardinality_level,
    sample_count,
    validate_cleanup_opt_in,
    version_tuple,
    write_snapshot,
)


class MetricsWorkloadTests(unittest.TestCase):
    def test_global_ray_stop_requires_explicit_opt_in(self):
        with self.assertRaisesRegex(ValueError, "every Ray process"):
            validate_cleanup_opt_in(False)
        validate_cleanup_opt_in(True)

    def test_sample_count_excludes_comments_and_blank_lines(self):
        payload = (
            b"# HELP ray_jobs Jobs\n# TYPE ray_jobs gauge\n\n"
            b"ray_jobs 3\nray_tasks{state=\"RUNNING\"} 1\n"
        )
        self.assertEqual(sample_count(payload), 2)

    def test_version_tuple(self):
        self.assertEqual(version_tuple("2.61.0"), (2, 61, 0))
        self.assertEqual(version_tuple("2.53.0.dev0"), (2, 53, 0))
        with self.assertRaises(ValueError):
            version_tuple("nightly")

    def test_cardinality_level_is_explicit_and_validated(self):
        for level in CARDINALITY_LEVELS:
            with self.subTest(level=level), patch.dict(os.environ, {}, clear=True):
                configure_cardinality_level(level)
                self.assertEqual(os.environ["RAY_metric_cardinality_level"], level)
        with self.assertRaises(ValueError):
            configure_cardinality_level("implicit-default")

    def test_snapshot_is_immutable_and_machine_readable(self):
        payload = b"# TYPE ray_jobs gauge\nray_jobs 1\n"
        with TemporaryDirectory() as tmp:
            result = write_snapshot(Path(tmp), "baseline", payload)
            self.assertEqual(Path(tmp, result["file"]).read_bytes(), payload)
            self.assertEqual(result["sha256"], hashlib.sha256(payload).hexdigest())
            self.assertEqual(result["sample_lines"], 1)
            self.assertEqual(result["bytes"], len(payload))


if __name__ == "__main__":
    unittest.main()
