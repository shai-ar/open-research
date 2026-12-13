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

    def _scenario(self, dirty=True):
        return [subprocess.CompletedProcess([], 0),
                subprocess.CompletedProcess([], int(dirty))] + (
                [subprocess.CompletedProcess([], 0)] if dirty else []) + [
                subprocess.CompletedProcess([], 0, stdout="abc123\n"),
                subprocess.CompletedProcess([], 0, stdout="refs/remotes/origin/main\n")]

    def _remote(self, sha):
        return subprocess.CompletedProcess([], 0, stdout=sha+"\trefs/heads/main\n")

    @patch("research_engine.subprocess.run")
    def test_push_failure_propagates(self, command):
        command.side_effect = self._scenario() + [self._remote("different"),
            subprocess.CalledProcessError(1, ["git", "push"]), self._remote("different")]
        with self.assertRaises(subprocess.CalledProcessError):
            engine.publish_stage()
        self.assertEqual(command.call_args.args[0],
                         ["git", "ls-remote", "--exit-code", "origin", "refs/heads/main"])

    @patch("research_engine.subprocess.run")
    def test_acknowledgement_lost_after_publication(self, command):
        command.side_effect = self._scenario() + [self._remote("different"),
            subprocess.TimeoutExpired(["git", "push"], 45),
            self._remote("abc123"), self._remote("abc123")]
        engine.publish_stage()
        self.assertEqual(command.call_count, 9)

    @patch("research_engine.subprocess.run")
    def test_readback_unavailable_fails_closed(self, command):
        command.side_effect = self._scenario() + [self._remote("different"),
            subprocess.CompletedProcess([], 0),
            subprocess.CalledProcessError(2, ["git", "ls-remote"])]
        with self.assertRaises(subprocess.CalledProcessError):
            engine.publish_stage()
        self.assertEqual(command.call_count, 8)

    @patch("research_engine.subprocess.run")
    def test_clean_index_recovers_unpublished_commit(self, command):
        command.side_effect = self._scenario(False) + [self._remote("different"),
            subprocess.CompletedProcess([], 0), self._remote("abc123")]
        engine.publish_stage()
        commands = [c.args[0] for c in command.call_args_list]
        self.assertIn(["git", "push", "origin", "HEAD:refs/heads/main"], commands)
        self.assertFalse(any(c[1] == "commit" for c in commands))

    @patch("research_engine.subprocess.run")
    def test_clean_index_already_published(self, command):
        command.side_effect = self._scenario(False) + [self._remote("abc123")]
        engine.publish_stage()
        self.assertEqual(command.call_count, 5)

    @patch("research_engine.subprocess.run")
    def test_successful_push_wrong_remote_fails_closed(self, command):
        command.side_effect = self._scenario(False) + [self._remote("different"),
            subprocess.CompletedProcess([], 0), self._remote("different")]
        with self.assertRaises(RuntimeError):
            engine.publish_stage()
