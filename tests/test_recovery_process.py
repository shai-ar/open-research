"""Crash actual recovery orchestration in separate processes, without live API writes."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta

from recovery_store import RecoveryStore
from recovery_watchdog import reconcile, record_key
from research_completion import complete

SLOT = datetime(2026, 12, 14, 16, 12, tzinfo=timezone.utc)
NOW = SLOT + timedelta(hours=3)
STATE = {"date": "2026-12-14", "repos": {"example/project": []}, "complete": True}
SHA = "a" * 40


class DiskBackend:
    """Independent persistent backend; each invocation opens a fresh connection."""
    def __init__(self, path, crash=""):
        self.store = RecoveryStore(path)
        self.crash = crash

    def read(self, key):
        return self.store.get("remote", key)

    def create(self, key, payload):
        if not self.store.put("remote", key, payload):
            raise RuntimeError("exists")
        if key.startswith("report-") and self.crash == "after-report":
            os._exit(18)
        if key.startswith("receipt-") and self.crash == "after-receipt":
            os._exit(19)


def worker(root, phase):
    backend = DiskBackend(root / "remote.db", phase)
    def dispatch(slot, key):
        assert backend.read(key) == {"slot": slot, "status": "requested"}
        if phase == "before-effect":
            os._exit(17)
        complete(STATE, slot, SHA, RecoveryStore(root / (phase + ".db")), backend)
    def verified_commit(sha):
        return sha == SHA and backend.read(record_key("report", STATE["date"])) == {
            "date": STATE["date"], "repos": STATE["repos"]}
    def verified_ci(sha):
        return backend.store.get("evidence", sha) == {"passed": True}
    reconcile([SLOT], NOW, backend, verified_commit, verified_ci, dispatch)


class RecoveryProcessTests(unittest.TestCase):
    def test_hard_exit_and_fresh_runner_replay(self):
        for phase, exit_code, expected in (
            ("before-effect", 17, 1),
            ("after-report", 18, 2),
            ("after-receipt", 19, 3),
        ):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                backend = DiskBackend(root / "remote.db")
                def invoke(stage):
                    return subprocess.run(
                        [sys.executable, "-m", "unittest", "-q",
                         "test_recovery_process.RecoveryProcessTests.test_child"],
                        env={**os.environ, "PYTHONPATH": os.pathsep.join(
                            (str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent))),
                             "RECOVERY_TEST_ROOT": tmp, "RECOVERY_TEST_PHASE": stage},
                        capture_output=True, timeout=15,
                    )
                def records():
                    with backend.store.connect() as db:
                        return db.execute("SELECT key,payload FROM records WHERE kind='remote' ORDER BY key").fetchall()
                self.assertEqual(invoke(phase).returncode, exit_code)
                self.assertEqual(len(records()), expected)
                for stage in ("fresh-one", "fresh-two"):
                    run = invoke(stage)
                    self.assertEqual(run.returncode, 0, run.stderr.decode())
                self.assertEqual(len(records()), 3)
                # A matching receipt alone still requires independent CI evidence.
                dispatched = []
                reconcile([SLOT], NOW, backend, lambda _: True, lambda _: False,
                          lambda *args: dispatched.append(args))
                self.assertEqual(len(dispatched), 1)
                backend.store.put("evidence", SHA, {"passed": True})
                self.assertEqual(reconcile([SLOT], NOW, backend, lambda _: True,
                    lambda sha: backend.store.get("evidence", sha) == {"passed": True},
                    lambda *_: self.fail("verified recovery redispatched")), [])
                self.assertEqual(len(records()), 3)

    def test_child(self):
        root = os.environ.get("RECOVERY_TEST_ROOT")
        if not root:
            self.skipTest("subprocess entry point")
        worker(Path(root), os.environ["RECOVERY_TEST_PHASE"])
