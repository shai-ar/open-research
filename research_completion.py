"""Completion publication for a verified research checkpoint."""
from recovery_publication import publish
from recovery_watchdog import record_key

def complete(state, slot, commit, store, backend):
    if state.get("complete") is not True:
        raise ValueError("Incomplete checkpoint")
    import re
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Invalid checkpoint revision")
    report = {"date": state["date"], "repos": state["repos"]}
    key = record_key("report", state["date"])
    store.enqueue(key, report)
    publish(key, report, backend.read, backend.create)
    receipt = {"slot": slot, "commit": commit, "status": "committed"}
    store.receipt(slot, receipt)
    publish(record_key("receipt", slot), receipt, backend.read, backend.create)
    return receipt
