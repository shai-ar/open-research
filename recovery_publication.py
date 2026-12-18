"""Publish immutable records through an injected remote storage adapter."""
from recovery_store import Conflict

def publish(key, payload, read, create):
    """Return only after matching remote readback; create must be conditional.

    read returns None only for a confirmed absent key. Transport errors propagate.
    create must never overwrite an existing record.
    """
    existing = read(key)
    if existing is not None:
        if existing != payload:
            raise Conflict(f"Remote record differs: {key}")
        return
    try:
        create(key, payload)
    except Exception:
        # A lost response or competing writer may have committed the record.
        existing = read(key)
        if existing is None:
            raise
        if existing != payload:
            raise Conflict(f"Remote record differs: {key}")
        return
    existing = read(key)
    if existing is None:
        raise RuntimeError(f"Remote publication not confirmed: {key}")
    if existing != payload:
        raise Conflict(f"Remote record differs: {key}")
