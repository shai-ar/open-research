"""Independent recovery evaluation with injected evidence and dispatch adapters."""
import hashlib
from execution_hooks import stale_slots
from recovery_publication import publish

def record_key(kind, identity):
    return kind + "-" + hashlib.sha256(identity.encode()).hexdigest()

def reconcile(slots, now, backend, verify_commit, verify_ci, dispatch):
    """Dispatch overdue slots with stable idempotency keys.

    Dispatch must deduplicate by key across retries. A dispatch receipt is not
    evidence of completed research; only independently verified execution is.
    """
    slots = list(slots)
    receipts = {slot.isoformat(): backend.read(record_key("receipt", slot.isoformat()))
                for slot in slots}
    overdue = stale_slots(slots, receipts, now, verify_commit=verify_commit, verify_ci=verify_ci)
    for slot in overdue:
        key = record_key("dispatch", slot)
        payload = {"slot": slot, "status": "requested"}
        existing = backend.read(key)
        if existing == payload:
            continue
        if existing is not None:
            raise RuntimeError("Conflicting dispatch record: " + key)
        dispatch(slot, key)
        publish(key, payload, backend.read, backend.create)
    return overdue
