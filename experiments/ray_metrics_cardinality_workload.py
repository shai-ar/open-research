"""Run a bounded, loopback-only Ray Data metrics-cardinality workload.

Requires an already-installed Ray release matching --expected-version. Raw
Prometheus snapshots are retained after baseline, every completed job, and an
idle interval. This measures exported series/scrape behavior, not process
memory retention or Prometheus TSDB retention.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

CARDINALITY_LEVELS = ("legacy", "recommended", "low")
DEFAULT_MAX_SNAPSHOT_BYTES = 16 * 1024 * 1024

JOB = """
import ray
ray.init(address="auto")
try:
    ds = ray.data.range(256, override_num_blocks=4)
    ds = ds.map_batches(lambda batch: batch, batch_size=64)
    rows = ds.take_all()
    assert len(rows) == 256, len(rows)
finally:
    ray.shutdown()
"""


def version_tuple(value: str) -> tuple[int, int, int]:
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", value)
    if not match:
        raise ValueError(f"unrecognized Ray version: {value!r}")
    return tuple(int(part) for part in match.groups())


def validate_cleanup_opt_in(allow_global_stop: bool) -> None:
    """Require explicit acknowledgement of Ray's process-global stop command."""
    if not allow_global_stop:
        raise ValueError(
            "ray stop --force terminates every Ray process in the current PID namespace, "
            "not only this cluster. Run inside a disposable container/VM with a private "
            "PID namespace and pass --allow-global-ray-stop."
        )


def configure_cardinality_level(level: str) -> None:
    """Set Ray's documented cardinality control before importing Ray."""
    if level not in CARDINALITY_LEVELS:
        raise ValueError(f"cardinality level must be one of {CARDINALITY_LEVELS}")
    os.environ["RAY_metric_cardinality_level"] = level


def sample_count(payload: bytes) -> int:
    """Count Prometheus sample lines, excluding comments and blank lines."""
    return sum(
        1 for line in payload.decode("utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    )


def snapshot(
    url: str, token: str | None, timeout: float,
    max_bytes: int = DEFAULT_MAX_SNAPSHOT_BYTES,
) -> bytes:
    headers = {"Accept": "text/plain; version=0.0.4"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if max_bytes < 1:
        raise ValueError("max_bytes must be positive")
    request = Request(url, headers=headers)
    with urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"metrics endpoint returned HTTP {response.status}")
        payload = response.read(max_bytes + 1)
        if len(payload) > max_bytes:
            raise ValueError(f"metrics snapshot exceeds configured {max_bytes}-byte limit")
        return payload


def capture_snapshot(
    directory: Path, label: str, url: str, token: str | None,
    timeout: float, max_bytes: int,
) -> dict:
    """Fetch one bounded scrape and persist it with its digest metadata."""
    return write_snapshot(directory, label, snapshot(url, token, timeout, max_bytes))


def write_snapshot(directory: Path, label: str, payload: bytes) -> dict:
    path = directory / f"{label}.prom"
    path.write_bytes(payload)
    return {
        "label": label,
        "file": path.name,
        "bytes": len(payload),
        "sample_lines": sample_count(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def assert_unauthenticated_rejected(url: str, timeout: float) -> int:
    """Require token-protected metrics endpoints to reject an anonymous scrape."""
    request = Request(url, headers={"Accept": "text/plain; version=0.0.4"})
    try:
        with urlopen(request, timeout=timeout) as response:
            raise RuntimeError(
                f"metrics endpoint accepted an unauthenticated scrape (HTTP {response.status})"
            )
    except HTTPError as exc:
        if exc.code not in (401, 403):
            raise RuntimeError(
                f"expected HTTP 401/403 without a token, got HTTP {exc.code}"
            ) from exc
        return exc.code


def fresh_control_command(args: argparse.Namespace, output_dir: Path) -> list[str]:
    """Build a one-job fresh-cluster control with the same version and settings."""
    return [
        sys.executable, str(Path(__file__).resolve()),
        "--expected-version", args.expected_version,
        "--cardinality-level", args.cardinality_level,
        "--jobs", "1",
        "--idle-seconds", str(args.idle_seconds),
        "--metrics-port", str(args.metrics_port),
        "--gcs-port", str(args.gcs_port),
        "--timeout", str(args.timeout),
        "--max-snapshot-bytes", str(args.max_snapshot_bytes),
        "--output-dir", str(output_dir),
        "--allow-global-ray-stop",
    ]


def run(command: list[str], env: dict[str, str], timeout: float) -> subprocess.CompletedProcess:
    return subprocess.run(
        command, env=env, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, timeout=timeout, check=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-version", required=True, help="Exact installed Ray version, e.g. 2.53.0")
    parser.add_argument("--cardinality-level", choices=CARDINALITY_LEVELS, default="recommended",
                        help="Explicit RAY_metric_cardinality_level; match this across version comparisons")
    parser.add_argument("--jobs", type=int, default=10)
    parser.add_argument("--idle-seconds", type=float, default=10)
    parser.add_argument("--metrics-port", type=int, default=8080)
    parser.add_argument("--gcs-port", type=int, default=6379)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--max-snapshot-bytes", type=int, default=DEFAULT_MAX_SNAPSHOT_BYTES,
                        help="Maximum bytes read from one metrics scrape (default: 16 MiB)")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--fresh-cluster-control", action="store_true",
        help="After the repeated-job run, start a separate fresh cluster and capture a one-job control.",
    )
    parser.add_argument(
        "--allow-global-ray-stop", action="store_true",
        help=("Acknowledge that cleanup uses ray stop --force, which terminates all Ray "
              "processes in this PID namespace. Use only in a disposable container/VM "
              "with a private PID namespace."),
    )
    args = parser.parse_args()
    try:
        validate_cleanup_opt_in(args.allow_global_ray_stop)
    except ValueError as exc:
        parser.error(str(exc))
    if args.max_snapshot_bytes < 1:
        parser.error("--max-snapshot-bytes must be positive")
    if args.jobs < 1 or args.jobs > 100 or args.idle_seconds < 0:
        parser.error("--jobs must be 1..100 and --idle-seconds non-negative")
    if not 1 <= args.metrics_port <= 65535 or not 1 <= args.gcs_port <= 65535:
        parser.error("ports must be in 1..65535")

    # Ray reads this setting during import; configure it before importing Ray
    # and inherit the same value in the ray CLI and child driver processes.
    configure_cardinality_level(args.cardinality_level)
    try:
        import ray
    except ImportError as exc:
        raise SystemExit("Install the requested Ray release in this environment first.") from exc
    if ray.__version__ != args.expected_version:
        raise SystemExit(
            f"Ray version mismatch: expected {args.expected_version}, got {ray.__version__}"
        )

    ray_cli = shutil.which("ray")
    if not ray_cli:
        raise SystemExit("ray CLI was not found on PATH")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    metadata = {
        "ray_version": ray.__version__,
        "ray_commit": getattr(ray, "__commit__", None),
        "cardinality_level": args.cardinality_level,
        "cardinality_environment_variable": "RAY_metric_cardinality_level",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "jobs": args.jobs,
        "idle_seconds": args.idle_seconds,
        "max_snapshot_bytes": args.max_snapshot_bytes,
        "bind_address": "127.0.0.1",
        "cleanup": "ray stop --force (global to this PID namespace; explicit opt-in required)",
        "ray_temp_dir": "isolated temporary directory under temporary HOME",
        "metrics_url": f"http://127.0.0.1:{args.metrics_port}/metrics",
        "snapshots": [],
        "authentication": {"token_generated": False, "unauthenticated_status": None},
        "fresh_cluster_control": None,
        "interpretation": (
            "Endpoint series and scrape cost only; this does not measure process memory "
            "or external Prometheus retention."
        ),
    }

    with tempfile.TemporaryDirectory(prefix="ray-metrics-cardinality-") as home:
        env = os.environ.copy()
        env["HOME"] = home
        ray_temp_dir = Path(home) / "ray-tmp"
        ray_temp_dir.mkdir(parents=True, exist_ok=True)
        env["RAY_TMPDIR"] = str(ray_temp_dir)
        env["RAY_USAGE_STATS_ENABLED"] = "0"
        env["RAY_USAGE_STATS_PROMPT_ENABLED"] = "0"
        env["RAY_metric_cardinality_level"] = args.cardinality_level
        token = None
        if version_tuple(ray.__version__) >= (2, 59, 0):
            run([ray_cli, "get-auth-token", "--generate"], env, args.timeout)
            token_path = Path(home) / ".ray" / "auth_token"
            if not token_path.is_file():
                raise RuntimeError("Ray auth-token generation did not create ~/.ray/auth_token")
            token = token_path.read_text(encoding="utf-8").strip()
            if not token:
                raise RuntimeError("Ray generated an empty auth token")

        start = [
            ray_cli, "start", "--head", "--node-ip-address=127.0.0.1",
            f"--port={args.gcs_port}", f"--metrics-export-port={args.metrics_port}",
            f"--temp-dir={ray_temp_dir}",
            "--include-dashboard=false", "--disable-usage-stats",
        ]
        started = False
        try:
            run(start, env, args.timeout)
            started = True
            metrics_url = metadata["metrics_url"]
            if token:
                metadata["authentication"]["token_generated"] = True
                metadata["authentication"]["unauthenticated_status"] = (
                    assert_unauthenticated_rejected(metrics_url, min(5, args.timeout))
                )
            deadline = time.monotonic() + args.timeout
            while True:
                try:
                    initial = snapshot(metrics_url, token, min(5, args.timeout), args.max_snapshot_bytes)
                    break
                except (HTTPError, URLError, TimeoutError, OSError):
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.5)

            metadata["snapshots"].append(write_snapshot(args.output_dir, "baseline", initial))
            for index in range(1, args.jobs + 1):
                run([sys.executable, "-c", JOB], env, args.timeout)
                metadata["snapshots"].append(
                    capture_snapshot(
                        args.output_dir, f"after-job-{index:03d}", metrics_url,
                        token, args.timeout, args.max_snapshot_bytes,
                    )
                )
            if args.idle_seconds:
                time.sleep(args.idle_seconds)
                metadata["snapshots"].append(
                    capture_snapshot(
                        args.output_dir, "after-idle", metrics_url, token,
                        args.timeout, args.max_snapshot_bytes,
                    )
                )
        finally:
            if started:
                subprocess.run(
                    [ray_cli, "stop", "--force"], env=env, text=True,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=args.timeout, check=False,
                )

    if args.fresh_cluster_control:
        control_dir = args.output_dir.resolve() / "fresh-cluster-control"
        command = fresh_control_command(args, control_dir)
        control_timeout = max(args.timeout * 3, args.timeout + args.idle_seconds + 30)
        subprocess.run(
            command, env=os.environ.copy(), text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=control_timeout, check=True,
        )
        control_run = json.loads(
            (control_dir / "run.json").read_text(encoding="utf-8")
        )
        metadata["fresh_cluster_control"] = {
            "status": "success",
            "run_file": "fresh-cluster-control/run.json",
            "ray_version": control_run["ray_version"],
            "cardinality_level": control_run["cardinality_level"],
            "snapshots": control_run["snapshots"],
            "authentication": control_run["authentication"],
        }

    metadata["finished_at"] = datetime.now(timezone.utc).isoformat()
    (args.output_dir / "run.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(metadata, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
