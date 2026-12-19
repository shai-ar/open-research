"""Publish immutable records through an injected remote storage adapter."""
import time

from recovery_store import Conflict

# A successful write may not immediately be visible via the Contents API.
# Two bounded read retries, never additional writes.
READBACK_DELAYS = (2, 5)


def _confirm(key, payload, read, sleep):
    for delay in (0, *READBACK_DELAYS):
        if delay:
            sleep(delay)
        existing = read(key)
        if existing is None:
            continue
        if existing != payload:
            raise Conflict(f"Remote record differs: {key}")
        return True
    return False


def publish(key, payload, read, create, *, sleep=None):
    """Return only after matching remote readback; create must be conditional.

    read returns None only for a confirmed absent key. After a single create
    attempt, allow brief visibility lag, including a lost acknowledgement.
    Transport errors and conflicting records fail closed. No retry writes.
    """
    if sleep is None:
        sleep = time.sleep
    existing = read(key)
    if existing is not None:
        if existing != payload:
            raise Conflict(f"Remote record differs: {key}")
        return
    try:
        create(key, payload)
    except Exception:
        # A lost response or competing writer may have committed the record.
        if not _confirm(key, payload, read, sleep):
            raise
        return
    if not _confirm(key, payload, read, sleep):
        raise RuntimeError(f"Remote publication not confirmed: {key}")
