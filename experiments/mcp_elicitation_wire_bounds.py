"""Compare MCP v2.4.1 superset and revision-specific elicitation validators.

The harness isolates model validation. It does not claim that a particular
transport dispatches through one of these models; that requires a separate
end-to-end protocol-path test.
"""
from __future__ import annotations

import importlib.metadata
import json
import platform
from typing import Any


def load_models() -> dict[str, type[Any]]:
    from mcp_types import ElicitResult as SupersetElicitResult
    from mcp_types._v2025_11_25 import ElicitResult as V2025ElicitResult
    from mcp_types._v2026_07_28 import ElicitResult as V2026ElicitResult

    return {
        "version_superset": SupersetElicitResult,
        "wire_2025_11_25": V2025ElicitResult,
        "wire_2026_07_28": V2026ElicitResult,
    }


def validate(model: type[Any], count: int) -> dict[str, str]:
    from pydantic import ValidationError

    payload = {
        "action": "accept",
        "content": {"choices": [f"choice-{index}" for index in range(count)]},
    }
    try:
        model.model_validate(payload)
    except ValidationError as exc:
        return {"result": "rejected", "error_type": type(exc).__name__}
    return {"result": "accepted", "error_type": ""}


def run(counts: list[int] | None = None) -> dict[str, object]:
    counts = counts if counts is not None else [999, 1000, 1001]
    if any(type(count) is not int or count < 0 for count in counts):
        raise ValueError("counts must contain non-negative integers")
    models = load_models()
    return {
        "experiment": "mcp-elicitation-wire-bounds",
        "environment": {
            "python": platform.python_version(),
            "mcp": importlib.metadata.version("mcp"),
            "mcp_types": importlib.metadata.version("mcp-types"),
            "pydantic": importlib.metadata.version("pydantic"),
        },
        "results": [
            {
                "choices": count,
                "models": {
                    name: validate(model, count)
                    for name, model in models.items()
                },
            }
            for count in counts
        ],
    }


def main() -> None:
    print(json.dumps(run(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
