"""Exercise real Git publication against a remote that rejects main writes."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from research_engine import prepare_state, publish_stage, run, REPOS


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True, timeout=15).stdout.strip()


class StateBranchTests(unittest.TestCase):
    def test_protected_main_and_fresh_runner_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bare = root / "remote.git"
            seed = root / "seed"
            root_runner = root / "runner"
            bare.mkdir()
            seed.mkdir()
            git(bare, "init", "--bare", "--initial-branch=main")
            git(seed, "init", "--initial-branch=main")
            git(seed, "config", "user.name", "Recovery test")
            git(seed, "config", "user.email", "recovery@example.invalid")
            (seed / "state").mkdir()
            (seed / "state" / ".keep").write_text("")
            git(seed, "add", ".")
            git(seed, "commit", "-m", "Seed")
            git(seed, "remote", "add", "origin", str(bare))
            git(seed, "push", "origin", "main")
            git(seed, "push", "origin", "main:research-state")
            main = git(bare, "rev-parse", "main")
            hook = bare / "hooks" / "pre-receive"
            hook.write_text("#!/bin/sh\nwhile read old new ref; do\n"
                            "  [ \"$ref\" != refs/heads/main ] || exit 1\n"
                            "done\n")
            hook.chmod(0o755)
            git(root, "clone", str(bare), str(root_runner))
            git(root_runner, "config", "user.name", "Recovery test")
            git(root_runner, "config", "user.email", "recovery@example.invalid")
            old = Path.cwd()
            try:
                os.chdir(root_runner)
                state = root / "worktree"
                prepare_state(state, "research-state")
                with self.assertRaisesRegex(RuntimeError, "outside the state branch"):
                    publish_stage(root_runner, "research-state")
                reads = []
                def getter(repo, _):
                    reads.append(repo)
                    return []
                def interruption():
                    publish_stage(state, "research-state")
                    raise TimeoutError("runner lost after remote stage commit")
                with self.assertRaises(TimeoutError):
                    run(state, "unused", getter=getter, day="2026-12-17", persist=interruption)
                self.assertEqual(reads, [REPOS[0]])
                self.assertEqual(git(bare, "rev-parse", "main"), main)
                durable = json.loads(git(bare, "show", "research-state:state/2026-12-17.json"))
                self.assertEqual(list(durable["repos"]), [REPOS[0]])
                # A fresh checkout of main fetches the persisted data branch.
                fresh = root / "fresh"
                git(root, "clone", str(bare), str(fresh))
                git(fresh, "config", "user.name", "Recovery test")
                git(fresh, "config", "user.email", "recovery@example.invalid")
                os.chdir(fresh)
                resumed = root / "resumed"
                prepare_state(resumed, "research-state")
                result = run(resumed, "unused", getter=getter, day="2026-12-17",
                             persist=lambda: publish_stage(resumed, "research-state"))
                self.assertTrue(result["complete"])
                self.assertEqual(reads, list(REPOS))
                self.assertEqual(json.loads(git(bare, "show", "research-state:state/2026-12-17.json")), result)
                self.assertEqual(git(bare, "rev-parse", "main"), main)
            finally:
                os.chdir(old)
