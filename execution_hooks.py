"""Evidence gates for engineering execution; no scheduler success inference."""
from datetime import datetime, timezone, timedelta
import re

def assess(receipt, expected_slot, now, verify_commit, verify_ci):
    """Return a conservative state; verifiers must independently read remote evidence."""
    if not isinstance(receipt, dict) or receipt.get("slot") != expected_slot:
        return "missing"
    if receipt.get("status") == "deferred":
        return "deferred"
    sha = receipt.get("commit", "")
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
        return "unverified"
    if not verify_commit(sha):
        return "unverified"
    if not verify_ci(sha):
        return "committed"
    return "ci_verified"

def stale_slots(expected_slots, receipts, now, grace=timedelta(hours=2)):
    """Find overdue slots without receipts; UTC timestamps avoid DST ambiguity."""
    if now.tzinfo is None:
        raise ValueError("timezone-aware clock required")
    return [slot.isoformat() for slot in expected_slots
            if now - slot >= grace and not (isinstance(receipts.get(slot.isoformat()), dict)
                and receipts[slot.isoformat()].get("slot") == slot.isoformat())]
