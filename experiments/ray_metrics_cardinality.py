"""Summarize Prometheus text snapshots for Ray metrics-cardinality investigations.

This tool analyzes already-collected exposition snapshots. It does not infer process
memory retention from series counts, and it never contacts a metrics endpoint unless
--url is explicitly supplied.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import Request, urlopen

_SAMPLE = re.compile(
    r'^(?P<name>[a-zA-Z_:][a-zA-Z0-9_:]*)'
    r'(?:\{(?P<labels>.*)\})?\s+'
    r'(?P<value>[^\s]+)(?:\s+(?P<timestamp>\d+))?$'
)
_LABEL = re.compile(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:\\.|[^"\\])*)"')


def _decode_label(value: str) -> str:
    out = []
    i = 0
    while i < len(value):
        if value[i] == "\\" and i + 1 < len(value):
            i += 1
            out.append({"n": "\n", "\\": "\\", '"': '"'}.get(value[i], value[i]))
        else:
            out.append(value[i])
        i += 1
    return "".join(out)


def parse_labels(raw: str | None) -> tuple[tuple[str, str], ...]:
    """Parse and canonicalize a Prometheus label set; reject malformed syntax."""
    if raw is None or raw == "":
        return ()
    labels = []
    pos = 0
    while pos < len(raw):
        match = _LABEL.match(raw, pos)
        if not match:
            raise ValueError(f"invalid label set near {raw[pos:]!r}")
        labels.append((match.group(1), _decode_label(match.group(2))))
        pos = match.end()
        if pos == len(raw):
            break
        if raw[pos] != ",":
            raise ValueError(f"expected comma in label set near {raw[pos:]!r}")
        pos += 1
    names = [name for name, _ in labels]
    if len(names) != len(set(names)):
        raise ValueError("duplicate label name")
    return tuple(sorted(labels))


def parse_exposition(text: str) -> dict:
    """Return family/type/sample/series/label cardinality without retaining values."""
    types: dict[str, str] = {}
    samples = []
    for line_number, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            fields = line.split()
            if len(fields) == 4 and fields[0] == "#" and fields[1] == "TYPE":
                types[fields[2]] = fields[3]
            continue
        match = _SAMPLE.match(line)
        if not match:
            raise ValueError(f"invalid sample at line {line_number}: {raw_line!r}")
        labels = parse_labels(match.group("labels"))
        try:
            float(match.group("value"))
        except ValueError as exc:
            raise ValueError(f"invalid sample value at line {line_number}") from exc
        samples.append((match.group("name"), labels))

    family_samples: Counter[str] = Counter()
    family_series: dict[str, set] = defaultdict(set)
    label_values: dict[str, set[str]] = defaultdict(set)
    dataset_operator_pairs: set[tuple[str, str]] = set()
    unique_series = set()

    for name, labels in samples:
        family = name
        if family not in types:
            for suffix in ("_bucket", "_sum", "_count"):
                candidate = name[:-len(suffix)] if name.endswith(suffix) else ""
                if candidate in types and types[candidate] in ("histogram", "summary"):
                    family = candidate
                    break
        key = (name, labels)
        unique_series.add(key)
        family_samples[family] += 1
        family_series[family].add(key)
        label_map = dict(labels)
        for label, value in labels:
            label_values[label].add(value)
        if "dataset" in label_map and "operator" in label_map:
            dataset_operator_pairs.add((label_map["dataset"], label_map["operator"]))

    families = {}
    for family in sorted(set(family_samples) | set(types)):
        families[family] = {
            "type": types.get(family, "unknown"),
            "samples": family_samples[family],
            "unique_series": len(family_series[family]),
        }
    return {
        "sample_lines": len(samples),
        "unique_series": len(unique_series),
        "family_count": len(families),
        "families": families,
        "label_cardinality": {
            key: len(values) for key, values in sorted(label_values.items())
        },
        "dataset_operator_pairs": len(dataset_operator_pairs),
        "histogram_sample_lines": sum(
            family_samples[name] for name, kind in types.items()
            if kind == "histogram"
        ),
    }


def summarize_snapshot(name: str, payload: bytes) -> dict:
    started = time.perf_counter_ns()
    report = parse_exposition(payload.decode("utf-8"))
    elapsed = time.perf_counter_ns() - started
    return {
        "source": name,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
        "parse_wall_ns": elapsed,
        **report,
    }


def read_url(url: str, timeout: float, token: str | None) -> bytes:
    headers = {"Accept": "text/plain; version=0.0.4"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, headers=headers)
    with urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"metrics endpoint returned HTTP {response.status}")
        return response.read(64 * 1024 * 1024 + 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", default=[], help="Prometheus text snapshot; repeatable")
    parser.add_argument("--url", action="append", default=[], help="Explicit metrics endpoint URL; repeatable")
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--bearer-token-env", help="Environment variable containing a test-only bearer token")
    parser.add_argument("--output", help="Write JSON report to this path instead of stdout")
    args = parser.parse_args()
    if not args.input and not args.url:
        parser.error("provide at least one --input or --url")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")

    import os
    token = os.environ.get(args.bearer_token_env) if args.bearer_token_env else None
    snapshots = []
    for path in args.input:
        payload = Path(path).read_bytes()
        snapshots.append(summarize_snapshot(path, payload))
    for url in args.url:
        payload = read_url(url, args.timeout, token)
        if len(payload) > 64 * 1024 * 1024:
            raise RuntimeError("metrics response exceeds 64 MiB safety limit")
        snapshots.append(summarize_snapshot(url, payload))
    report = {
        "schema_version": 1,
        "snapshots": snapshots,
        "comparison": [
            {
                "from": left["source"],
                "to": right["source"],
                "sample_line_delta": right["sample_lines"] - left["sample_lines"],
                "unique_series_delta": right["unique_series"] - left["unique_series"],
                "dataset_operator_pair_delta": right["dataset_operator_pairs"] - left["dataset_operator_pairs"],
            }
            for left, right in zip(snapshots, snapshots[1:])
        ],
        "limitations": [
            "Series cardinality is not process-memory retention.",
            "A text snapshot cannot identify the component retaining a series.",
            "Snapshot order is the supplied input/URL order.",
        ],
    }
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
