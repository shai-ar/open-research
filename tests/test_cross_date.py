import tempfile
import unittest
from pathlib import Path
from research_engine import atomic, run, REPOS

class CrossDateCooldown(unittest.TestCase):
    def test_midnight_and_expiry(self):
        with tempfile.TemporaryDirectory() as root:
            atomic(Path(root)/"state"/"2026-12-10.json",
                   {"date":"2026-12-10","repos":{},"retry_at":200})
            calls = []
            def getter(repo, token):
                calls.append(repo)
                return []
            run(root, "", getter=getter, day="2026-12-11", clock=lambda:199)
            self.assertEqual(calls, [])
            state = run(root, "", getter=getter, day="2026-12-11", clock=lambda:200)
            self.assertEqual(calls, list(REPOS))
            self.assertTrue(state["complete"])
