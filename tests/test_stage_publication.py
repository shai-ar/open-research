import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess
import research_engine as engine

class StagePublicationTests(unittest.TestCase):
    def test_publication_failure_stops_next_read_and_resume(self):
        with tempfile.TemporaryDirectory() as root:
            reads = []
            def getter(repo, token):
                reads.append(repo)
                return []
            def fail():
                raise RuntimeError("push failed")
            with self.assertRaises(RuntimeError):
                engine.run(root, "dummy", getter=getter, day="2026-12-11", persist=fail)
            self.assertEqual(reads, [engine.REPOS[0]])
            state = json.loads((Path(root)/"state/2026-12-11.json").read_text())
            self.assertIn(engine.REPOS[0], state["repos"])
            snapshots = []
            engine.run(root, "dummy", getter=getter, day="2026-12-11",
                       persist=lambda: snapshots.append(json.loads((Path(root)/"state/2026-12-11.json").read_text())))
            self.assertEqual(reads, list(engine.REPOS))
            self.assertEqual(len(snapshots), len(engine.REPOS)-1)
            self.assertTrue(snapshots[-1]["complete"])

    @patch("research_engine.subprocess.run")
    def test_push_failure_propagates(self, command):
        command.side_effect = [subprocess.CompletedProcess([], 0),
                               subprocess.CompletedProcess([], 1),
                               subprocess.CompletedProcess([], 0),
                               subprocess.CalledProcessError(1, ["git", "push"])]
        with self.assertRaises(subprocess.CalledProcessError):
            engine.publish_stage()
        self.assertEqual(command.call_args.args[0], ["git", "push"])
