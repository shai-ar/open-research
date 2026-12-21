"""Independent, fail-closed indexed-checkpoint preflight for CPU experiments.

This is not a native vLLM loader change. Inputs must be a stable checkpoint
snapshot: header validation cannot prevent a concurrent file replacement.
"""
from collections import defaultdict
import json
from pathlib import Path, PurePosixPath


class IndexIntegrityError(ValueError):
    """The selected checkpoint cannot satisfy its declared weight assignments."""


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise IndexIntegrityError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def _contained(root, path):
    try:
        resolved = path.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, RuntimeError, ValueError) as exc:
        raise IndexIntegrityError(f"missing or out-of-root file: {path}") from exc
    if not resolved.is_file():
        raise IndexIntegrityError(f"not a regular file: {path}")
    return resolved


def strict_allowlist(root, index_name, selected_paths, open_header):
    """Return exact iterator-path -> allowed weights; None only for absent index.

    Raise IndexIntegrityError before iteration for invalid index contents,
    incomplete/ambiguous shard selection or missing assigned tensors. The
    supplied header opener is the real safetensors.safe_open in runtime tests.
    """
    root = Path(root).resolve(strict=True)
    index_rel = PurePosixPath(index_name)
    if index_rel.is_absolute() or ".." in index_rel.parts or not index_rel.parts:
        raise IndexIntegrityError("invalid index path")
    index = root / index_rel
    if not index.exists() and not index.is_symlink():
        return None
    index = _contained(root, index)
    try:
        data = json.loads(index.read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise IndexIntegrityError("invalid checkpoint index JSON") from exc
    weights = data.get("weight_map") if isinstance(data, dict) else None
    if not isinstance(weights, dict) or not weights:
        raise IndexIntegrityError("weight_map must be a nonempty object")

    declared = defaultdict(set)
    for name, file in weights.items():
        if not isinstance(name, str) or not name or not isinstance(file, str) or not file:
            raise IndexIntegrityError("invalid weight assignment")
        relative = PurePosixPath(file)
        if (relative.is_absolute() or ".." in relative.parts or "\\" in file
                or relative.suffix != ".safetensors"):
            raise IndexIntegrityError(f"invalid shard path: {file!r}")
        declared[_contained(root, root / relative)].add(name)

    selected = {}
    for raw in selected_paths:
        path = _contained(root, Path(raw))
        if path in selected:
            raise IndexIntegrityError("duplicate selected shard")
        selected[path] = str(raw)
    if selected.keys() != declared.keys():
        raise IndexIntegrityError("selected shards do not match index assignments")

    allow = {}
    for path, names in declared.items():
        raw = selected[path]
        try:
            with open_header(raw, framework="pt") as header:
                missing = names - set(header.keys())
        except Exception as exc:
            raise IndexIntegrityError(f"invalid shard header: {raw}") from exc
        if missing:
            raise IndexIntegrityError(f"missing declared tensors in {raw}: {sorted(missing)}")
        allow[raw] = names
    return allow
