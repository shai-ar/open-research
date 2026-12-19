"""Remote non-production fault canary, isolated by workflow run and phase."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta

from github_recovery_backend import GitHubRecoveryBackend
from recovery_store import RecoveryStore
from recovery_publication import publish, READBACK_DELAYS
from recovery_watchdog import reconcile, record_key
from research_completion import complete

BRANCH = "research-recovery-smoke"
SLOT = datetime.fromisoformat("2026-12-11T17:12:00+01:00")
NOW = SLOT + timedelta(hours=3)
STATE = {"date": "2026-12-11", "repos": {"canary/synthetic": []}, "complete": True}
CASES = {"before": (17, 1), "report": (18, 2), "receipt": (19, 3)}


class LocalBackend:
    def __init__(self, path):
        self.store = RecoveryStore(path)
    def read(self, key):
        return self.store.get("canary", key)
    def create(self, key, payload):
        if not self.store.put("canary", key, payload):
            raise RuntimeError("exists")


class NamespacedBackend:
    def __init__(self, inner, namespace, case, crash=False):
        if not re.fullmatch(r"[0-9]{1,20}-[0-9]{1,6}", namespace) or case not in CASES:
            raise ValueError("Invalid canary namespace")
        self.inner = inner
        self.prefix = f"smoke-{namespace}-{case}-"
        self.crash = crash
        self.case = case
        self.writes = 0

    def read(self, key):
        return self.inner.read(self.prefix + key)

    def create(self, key, payload):
        self.inner.create(self.prefix + key, payload)
        self.writes += 1
        # The actual remote write succeeded; abruptly drop orchestration
        # before immutable-publication readback can acknowledge the effect.
        if self.crash and key.startswith(self.case + "-") and self.case != "before":
            os._exit(CASES[self.case][0])


def backend(namespace, case, crash=False):
    local = os.environ.get("SMOKE_LOCAL_DB")
    storage = LocalBackend(local) if local else GitHubRecoveryBackend(
        os.environ["GITHUB_TOKEN"], branch=BRANCH)
    return NamespacedBackend(storage, namespace, case, crash)


def revision(namespace, case):
    # Synthetic canary identifier only, never a production checkpoint SHA.
    return hashlib.sha1(f"canary-{namespace}-{case}".encode()).hexdigest()


def effects(remote):
    return [remote.read(record_key(kind, identity)) for kind, identity in (
        ("dispatch", SLOT.isoformat()), ("report", STATE["date"]),
        ("receipt", SLOT.isoformat()))]


def execute(remote, namespace, case, crash=False):
    sha = revision(namespace, case)
    with tempfile.TemporaryDirectory() as root:
        def dispatch(slot, key):
            if remote.read(key) != {"slot": slot, "status": "requested"}:
                raise RuntimeError("Missing durable dispatch intent")
            if crash and case == "before":
                os._exit(17)
            complete(STATE, slot, sha, RecoveryStore(Path(root) / "runner.db"), remote)
        # Production CI evidence is not fabricated by this canary. Until
        # independent proof exists, replay is required even with a receipt.
        reconcile([SLOT], NOW, remote, lambda _: False, lambda _: False, dispatch)


def inject(namespace):
    results = []
    for case, (exit_code, count) in CASES.items():
        remote = backend(namespace, case)
        if any(x is not None for x in effects(remote)):
            raise RuntimeError("Canary namespace already exists")
        proc = subprocess.run([sys.executable, "-m", "experiments.live_recovery_smoke",
                               "child", namespace, "--case", case], timeout=120)
        actual = effects(remote)
        if proc.returncode != exit_code or sum(x is not None for x in actual) != count:
            raise RuntimeError(f"Incorrect fault result {case}: exit={proc.returncode}")
        results.append({"case": case, "exit": proc.returncode, "durable_records": count})
    print(json.dumps(results), flush=True)


def resume(namespace):
    results = []
    for case, (_, count) in CASES.items():
        remote = backend(namespace, case)
        before = effects(remote)
        if sum(x is not None for x in before) != count:
            raise RuntimeError(f"Unexpected pre-recovery records for {case}")
        execute(remote, namespace, case)
        expected = [{"slot": SLOT.isoformat(), "status": "requested"},
                    {"date": STATE["date"], "repos": STATE["repos"]},
                    {"slot": SLOT.isoformat(), "commit": revision(namespace, case),
                     "status": "committed"}]
        if effects(remote) != expected or remote.writes != 3 - count:
            raise RuntimeError(f"Incomplete or duplicated recovery for {case}")
        replay = backend(namespace, case)
        execute(replay, namespace, case)
        if effects(replay) != expected or replay.writes:
            raise RuntimeError(f"Replay changed immutable records for {case}")
        results.append({"case": case, "recovered_records": 3,
                        "new_writes": remote.writes, "replay_writes": replay.writes})
    print(json.dumps(results), flush=True)


def visibility(namespace):
    """Real isolated create plus two deliberately suppressed readbacks.

    This exercises the production bounded confirmation path with an actual
    immutable write; the visibility lag itself is injected, not attributed
    to the live API.
    """
    remote = backend(namespace, "before")
    key = record_key("visibility", namespace)
    payload = {"namespace": namespace, "scenario": "delayed-readback"}
    if remote.read(key) is not None:
        raise RuntimeError("Canary namespace already exists")
    suppressed = 0

    def read(key):
        nonlocal suppressed
        if remote.writes and suppressed < len(READBACK_DELAYS):
            suppressed += 1
            return None
        return remote.read(key)

    publish(key, payload, read, remote.create)
    replay = backend(namespace, "before")
    publish(key, payload, replay.read, replay.create)
    if remote.writes != 1 or replay.writes or replay.read(key) != payload:
        raise RuntimeError("Visibility canary failed immutable readback")
    print(json.dumps({"suppressed_reads": suppressed, "writes": remote.writes,
                      "replay_writes": replay.writes, "readback": "verified"}),
          flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("inject", "resume", "visibility", "child"))
    parser.add_argument("namespace")
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    if args.mode == "inject":
        inject(args.namespace)
    elif args.mode == "resume":
        resume(args.namespace)
    elif args.mode == "visibility":
        visibility(args.namespace)
    else:
        execute(backend(args.namespace, args.case, crash=True), args.namespace,
                args.case, crash=True)


if __name__ == "__main__":
    main()
