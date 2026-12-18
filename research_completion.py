"""Completion publication for a verified research checkpoint."""
from recovery_publication import publish
from recovery_store import Conflict
from recovery_watchdog import record_key

def complete(state, slot, commit, store, backend, *, run_info=None, after_report=lambda: None):
    if state.get("complete") is not True:
        raise ValueError("Incomplete checkpoint")
    import re
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Invalid checkpoint revision")
    report = {"date": state["date"], "repos": state["repos"]}
    key = record_key("report", state["date"])
    store.enqueue(key, report)
    publish(key, report, backend.read, backend.create)
    after_report()
    if run_info is not None:
        # Keep the first independently checkable CI reference immutable across
        # fresh workflow attempts. Never infer test success from this reference.
        if any(type(run_info.get(k)) is not int or run_info[k] <= 0
               for k in ("run_id", "run_attempt")):
            raise ValueError("Invalid workflow evidence reference")
        evidence_key = record_key("ci", slot)
        evidence = backend.read(evidence_key)
        identity = {"slot": slot, "commit": commit}
        if evidence is None:
            evidence = {**identity, **{k: run_info[k] for k in ("run_id", "run_attempt")}}
        if (not isinstance(evidence, dict) or
                any(evidence.get(k) != v for k, v in identity.items()) or
                any(type(evidence.get(k)) is not int or evidence[k] <= 0
                    for k in ("run_id", "run_attempt"))):
            raise Conflict("Incompatible workflow evidence for slot")
        publish(evidence_key, evidence, backend.read, backend.create)
    receipt = {"slot": slot, "commit": commit, "status": "committed"}
    store.receipt(slot, receipt)
    publish(record_key("receipt", slot), receipt, backend.read, backend.create)
    return receipt

