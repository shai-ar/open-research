import hashlib
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from experiments.ray_metrics_cardinality_workload import (
    CARDINALITY_LEVELS,
    capture_snapshot,
    configure_cardinality_level,
    snapshot,
    sample_count,
    validate_cleanup_opt_in,
    assert_unauthenticated_rejected,
    fresh_control_command,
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

    def test_snapshot_read_is_bounded_and_rejects_oversize_payload(self):
        class Response:
            status = 200
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, limit):
                self.limit = limit
                return b"x" * limit

        response = Response()
        with patch("experiments.ray_metrics_cardinality_workload.urlopen", return_value=response):
            with self.assertRaisesRegex(ValueError, "exceeds configured 4-byte limit"):
                snapshot("http://127.0.0.1:8080/metrics", None, 1, 4)
        self.assertEqual(response.limit, 5)

        with self.assertRaisesRegex(ValueError, "must be positive"):
            snapshot("http://127.0.0.1:8080/metrics", None, 1, 0)

    def test_every_capture_path_passes_the_configured_byte_limit(self):
        with patch(
            "experiments.ray_metrics_cardinality_workload.snapshot",
            return_value=b"metric 1\\n",
        ) as fetch, patch(
            "experiments.ray_metrics_cardinality_workload.write_snapshot",
            return_value={"label": "after-idle"},
        ):
            result = capture_snapshot(
                Path("."), "after-idle", "http://127.0.0.1:8080/metrics",
                "token", 3, 17,
            )
        self.assertEqual(result, {"label": "after-idle"})
        fetch.assert_called_once_with(
            "http://127.0.0.1:8080/metrics", "token", 3, 17
        )

    def test_unauthenticated_metrics_probe_requires_401_or_403(self):
        from urllib.error import HTTPError

        for status in (401, 403):
            with self.subTest(status=status), patch(
                "experiments.ray_metrics_cardinality_workload.urlopen",
                side_effect=HTTPError(
                    "http://127.0.0.1:8080/metrics", status, "denied", {}, None
                ),
            ):
                self.assertEqual(
                    assert_unauthenticated_rejected(
                        "http://127.0.0.1:8080/metrics", 1
                    ),
                    status,
                )

        class Response:
            status = 200
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        with patch(
            "experiments.ray_metrics_cardinality_workload.urlopen",
            return_value=Response(),
        ):
            with self.assertRaisesRegex(RuntimeError, "accepted an unauthenticated"):
                assert_unauthenticated_rejected(
                    "http://127.0.0.1:8080/metrics", 1
                )

    def test_fresh_control_reuses_release_and_cardinality_but_is_one_job(self):
        import argparse

        args = argparse.Namespace(
            expected_version="2.61.0",
            cardinality_level="recommended",
            idle_seconds=10,
            metrics_port=8080,
            gcs_port=6379,
            timeout=90,
            max_snapshot_bytes=4096,
        )
        command = fresh_control_command(args, Path("artifacts/fresh"))
        self.assertEqual(
            command[command.index("--expected-version") + 1], "2.61.0"
        )
        self.assertEqual(
            command[command.index("--cardinality-level") + 1], "recommended"
        )
        self.assertEqual(command[command.index("--jobs") + 1], "1")
        self.assertNotIn("--fresh-cluster-control", command)
        self.assertIn("--allow-global-ray-stop", command)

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
