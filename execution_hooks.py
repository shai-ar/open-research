"""Evidence gates for engineering execution; no scheduler success inference."""
from datetime import datetime, timezone, timedelta
import re

def assess(receipt, expected_slot, now, verify_commit, verify_ci):
    """Return a conservative state; verifiers must independently read remote evidence."""
    if not isinstance(receipt, dict) or receipt.get("slot") != expected_slot:
        return "missing"
    if receipt.get("status") == "deferred":
        return "deferred"
    if receipt.get("status") != "committed":
        return "unverified"
    sha = receipt.get("commit", "")
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
        return "unverified"
    if not verify_commit(sha):
        return "unverified"
    if not verify_ci(sha):
        return "committed"
    return "ci_verified"

def stale_slots(expected_slots, receipts, now, grace=timedelta(hours=2), *,
                verify_commit=lambda _: False, verify_ci=lambda _: False):
    """Return overdue slots unless independently verified evidence exists."""
    if now.utcoffset() is None:
        raise ValueError("timezone-aware clock required")
    overdue = []
    for slot in expected_slots:
        if slot.utcoffset() is None:
            raise ValueError("timezone-aware slot required")
        if now.astimezone(timezone.utc) - slot.astimezone(timezone.utc) < grace:
            continue
        key = slot.isoformat()
        if assess(receipts.get(key), key, now, verify_commit, verify_ci) != "ci_verified":
            overdue.append(key)
    return overdue

