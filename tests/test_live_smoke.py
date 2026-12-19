"""Reproduce the exact hosted canary orchestration against a local durable adapter."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class LiveSmokeContract(unittest.TestCase):
    def test_inject_then_fresh_process_resume(self):
        with tempfile.TemporaryDirectory() as root:
            env = {**os.environ, "SMOKE_LOCAL_DB": str(Path(root) / "smoke.db")}
            def run(mode):
                proc = subprocess.run([sys.executable, "-m", "experiments.live_recovery_smoke",
                                       mode, "123456-1"], env=env, check=True,
                                      capture_output=True, text=True, timeout=30)
                return json.loads(proc.stdout)
            self.assertEqual([x["exit"] for x in run("inject")], [17, 18, 19])
            summary = run("resume")
            self.assertEqual([x["new_writes"] for x in summary], [2, 1, 0])
            self.assertEqual([x["replay_writes"] for x in summary], [0, 0, 0])
            self.assertEqual(run("visibility"), {"suppressed_reads": 2,
                "writes": 1, "replay_writes": 0, "readback": "verified"})
