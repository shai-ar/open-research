"""Compare standard-library and pydantic-core JSON nesting boundaries.

This is a measurement harness, not a transport server or a claim about a
particular MCP release. Run it in the target lockfile environment to establish
the exact dependency behavior.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
from typing import Callable


def nested_array(depth: int) -> str:
    if type(depth) is not int or depth < 0:
        raise ValueError("depth must be a non-negative integer")
    return "[" * depth + "0" + "]" * depth


def measure(parser: Callable[[str], object], payload: str) -> dict[str, str]:
    try:
        parser(payload)
    except Exception as exc:  # Record parser behavior, including implementation errors.
        return {"result": "rejected", "error_type": type(exc).__name__,
                "error": str(exc).splitlines()[0][:160]}
    return {"result": "accepted", "error_type": "", "error": ""}


def run(depths: list[int]) -> dict[str, object]:
    parsers: dict[str, tuple[Callable[[str], object], str]] = {
        "stdlib-json": (json.loads, platform.python_version()),
    }
    try:
        import pydantic_core
    except ImportError:
        pass
    else:
        parsers["pydantic-core"] = (
            pydantic_core.from_json, pydantic_core.__version__
        )

    rows = []
    for depth in depths:
        payload = nested_array(depth)
        rows.append({
            "depth": depth,
            "payload_bytes": len(payload.encode("utf-8")),
            "parsers": {
                name: {"version": version, **measure(parser, payload)}
                for name, (parser, version) in parsers.items()
            },
        })
    return {
        "experiment": "mcp-bounded-json-nesting",
        "environment": {"python": platform.python_version()},
        "parsers_available": sorted(parsers),
        "results": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depths", nargs="+", type=int,
                        default=[190, 199, 200, 201, 250, 300])
    args = parser.parse_args()
    print(json.dumps(run(args.depths), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
