"""Compare bounded Ray metrics snapshots from two pinned CPU releases.

The comparison is limited to exported Prometheus exposition. It does not infer
process-memory retention, TSDB retention, multi-node scaling or production behavior.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

try:
    from .ray_metrics_cardinality import summarize_snapshot
except ImportError:  # Direct script execution places experiments/ on sys.path.
    from ray_metrics_cardinality import summarize_snapshot

VERSIONS = ("2.53.0", "2.61.0")
DELTA_FIELDS = (
    "bytes",
    "sample_lines",
    "unique_series",
    "family_count",
    "dataset_operator_pairs",
    "histogram_sample_lines",
)


def load_run(run_json: Path) -> dict:
    metadata = json.loads(run_json.read_text(encoding="utf-8"))
    version = metadata.get("ray_version")
    if version not in VERSIONS:
        raise ValueError(f"{run_json}: unsupported Ray version {version!r}")
    snapshots = metadata.get("snapshots")
    if not isinstance(snapshots, list) or not snapshots:
        raise ValueError(f"{run_json}: no snapshots recorded")

    parsed = {}
    for item in snapshots:
        label = item.get("label")
        filename = item.get("file")
        if not isinstance(label, str) or not label or not isinstance(filename, str):
            raise ValueError(f"{run_json}: invalid snapshot metadata {item!r}")
        if label in parsed:
            raise ValueError(f"{run_json}: duplicate snapshot label {label!r}")
        path = run_json.parent / filename
        payload = path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        if digest != item.get("sha256"):
            raise ValueError(f"{path}: SHA-256 does not match run.json")
        report = summarize_snapshot(filename, payload)
        if report["bytes"] != item.get("bytes"):
            raise ValueError(f"{path}: byte count does not match run.json")
        if report["sample_lines"] != item.get("sample_lines"):
            raise ValueError(f"{path}: sample count does not match run.json")
        parsed[label] = {
            field: report[field]
            for field in (
                "bytes", "sample_lines", "unique_series", "family_count",
                "dataset_operator_pairs", "histogram_sample_lines",
                "label_cardinality", "families",
            )
        }

    fresh_control = metadata.get("fresh_cluster_control")
    if fresh_control is not None:
        if not isinstance(fresh_control, dict) or fresh_control.get("status") != "success":
            raise ValueError(f"{run_json}: fresh-cluster control is not successful")
        control_ref = fresh_control.get("run_file")
        if not isinstance(control_ref, str):
            raise ValueError(f"{run_json}: invalid fresh-cluster run_file")
        control_relative = Path(control_ref)
        if control_relative.is_absolute() or ".." in control_relative.parts:
            raise ValueError(f"{run_json}: fresh-cluster run_file must stay within the artifact")
        control_run = load_run(run_json.parent / control_relative)
        if control_run["ray_version"] != version:
            raise ValueError(f"{run_json}: fresh-cluster Ray version does not match")
        if control_run["cardinality_level"] != metadata.get("cardinality_level"):
            raise ValueError(f"{run_json}: fresh-cluster cardinality level does not match")
        if control_run["jobs"] != 1:
            raise ValueError(f"{run_json}: fresh-cluster control must contain exactly one job")
    else:
        control_run = None

    return {
        "ray_version": version,
        "ray_commit": metadata.get("ray_commit"),
        "cardinality_level": metadata.get("cardinality_level"),
        "jobs": metadata.get("jobs"),
        "idle_seconds": metadata.get("idle_seconds"),
        "max_snapshot_bytes": metadata.get("max_snapshot_bytes"),
        "snapshots": parsed,
        "fresh_cluster_control": control_run,
    }


def _delta(left: dict, right: dict) -> dict:
    return {field: right[field] - left[field] for field in DELTA_FIELDS}


def _compare_snapshot_sets(base: dict, candidate: dict) -> list[dict]:
    base_labels = list(base["snapshots"])
    candidate_labels = list(candidate["snapshots"])
    if base_labels != candidate_labels:
        raise ValueError(
            f"snapshot sequences differ: {base_labels!r} vs {candidate_labels!r}"
        )
    if not base_labels or base_labels[0] != "baseline":
        raise ValueError("first snapshot must be baseline")
    return [
        {
            "label": label,
            "ray_2_53_0": base["snapshots"][label],
            "ray_2_61_0": candidate["snapshots"][label],
            "delta_2_61_minus_2_53": _delta(
                base["snapshots"][label], candidate["snapshots"][label]
            ),
        }
        for label in base_labels
    ]


def compare_runs(root: Path) -> dict:
    # Only the version artifact roots are primary runs. A fresh-cluster
    # control is nested beneath each root and must not be mistaken for a
    # third/fourth version run.
    run_files = sorted(root.glob("*/run.json"))
    runs = [load_run(path) for path in run_files]
    by_version = {run["ray_version"]: run for run in runs}
    if set(by_version) != set(VERSIONS) or len(runs) != 2:
        raise ValueError(
            f"expected exactly one run for {VERSIONS}, found "
            f"{sorted(by_version)} across {len(runs)} primary run.json files"
        )

    base, candidate = (by_version[version] for version in VERSIONS)
    for field in ("cardinality_level", "jobs", "idle_seconds", "max_snapshot_bytes"):
        if base[field] != candidate[field]:
            raise ValueError(
                f"comparison is not matched: {field} differs "
                f"({base[field]!r} vs {candidate[field]!r})"
            )

    comparisons = _compare_snapshot_sets(base, candidate)
    base_control = base["fresh_cluster_control"]
    candidate_control = candidate["fresh_cluster_control"]
    if (base_control is None) != (candidate_control is None):
        raise ValueError("fresh-cluster controls must be present for both versions or neither")
    fresh_comparisons = []
    if base_control is not None:
        for field in ("cardinality_level", "jobs", "idle_seconds", "max_snapshot_bytes"):
            if base_control[field] != candidate_control[field]:
                raise ValueError(
                    f"fresh-cluster controls are not matched: {field} differs "
                    f"({base_control[field]!r} vs {candidate_control[field]!r})"
                )
        fresh_comparisons = _compare_snapshot_sets(base_control, candidate_control)

    def endpoint_delta(run: dict) -> dict:
        first = run["snapshots"]["baseline"]
        last = run["snapshots"].get("after-idle", run["snapshots"][list(run["snapshots"])[-1]])
        return _delta(first, last)

    report = {
        "schema_version": 2 if fresh_comparisons else 1,
        "method": {
            "versions": list(VERSIONS),
            "cardinality_level": base["cardinality_level"],
            "jobs": base["jobs"],
            "idle_seconds": base["idle_seconds"],
            "max_snapshot_bytes": base["max_snapshot_bytes"],
            "same_cpu_container_limits": "2 CPUs, 7 GiB memory, 1 GiB /dev/shm",
            "process_isolation": "separate disposable Docker container per Ray version; private PID namespace",
            "fresh_cluster_control": "one job in a separate cluster per version" if fresh_comparisons else None,
        },
        "runs": {
            version: {
                "ray_commit": by_version[version]["ray_commit"],
                "baseline_to_final_delta": endpoint_delta(by_version[version]),
                "fresh_cluster_control_baseline_to_final_delta": (
                    endpoint_delta(by_version[version]["fresh_cluster_control"])
                    if by_version[version]["fresh_cluster_control"] is not None else None
                ),
            }
            for version in VERSIONS
        },
        "snapshot_comparisons": comparisons,
        "fresh_cluster_control_comparisons": fresh_comparisons,
        "limitations": [
            "Prometheus exposition series and scrape bytes are not process-memory retention.",
            "A single-node CPU workload does not establish multi-node scaling or production behavior.",
            "Ray versions use separate ephemeral containers; hardware equivalence is runner-level, not a controlled benchmark lab.",
            "No statistical significance or performance claim is made from one run per version.",
        ],
    }
    return report

def render_markdown(report: dict) -> str:
    lines = [
        "# Ray metrics version comparison",
        "",
        f"Versions: {', '.join(report['method']['versions'])}",
        f"Cardinality level: {report['method']['cardinality_level']}; "
        f"jobs: {report['method']['jobs']}; idle: {report['method']['idle_seconds']} s.",
        "",
        "| Snapshot | 2.53.0 unique series | 2.61.0 unique series | Delta |",
        "|---|---:|---:|---:|",
    ]
    for item in report["snapshot_comparisons"]:
        lines.append(
            f"| {item['label']} | {item['ray_2_53_0']['unique_series']} | "
            f"{item['ray_2_61_0']['unique_series']} | "
            f"{item['delta_2_61_minus_2_53']['unique_series']:+d} |"
        )
    fresh = report.get("fresh_cluster_control_comparisons", [])
    if fresh:
        lines.extend([
            "",
            "## Fresh-cluster control",
            "",
            "| Snapshot | 2.53.0 unique series | 2.61.0 unique series | Delta |",
            "|---|---:|---:|---:|",
        ])
        for item in fresh:
            lines.append(
                f"| {item['label']} | {item['ray_2_53_0']['unique_series']} | "
                f"{item['ray_2_61_0']['unique_series']} | "
                f"{item['delta_2_61_minus_2_53']['unique_series']:+d} |"
            )
    lines.extend(["", "## Limitations", ""])
    lines.extend(f"- {item}" for item in report["limitations"])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("comparison.json"))
    parser.add_argument("--markdown", type=Path, default=Path("comparison.md"))
    args = parser.parse_args()
    report = compare_runs(args.artifact_root)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
