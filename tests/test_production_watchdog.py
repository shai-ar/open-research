import unittest
from datetime import datetime, timedelta
from unittest.mock import Mock

from production_watchdog import verify_commit, verify_ci, recover, TEST_STEP
from recovery_watchdog import record_key
from research_engine import REPOS

SLOT = datetime.fromisoformat("2026-12-17T17:12:00+01:00")
KEY = SLOT.isoformat()
SHA = "a" * 40
DAY = SLOT.date().isoformat()
STATE = {"date": DAY, "complete": True, "repos": {repo: [] for repo in REPOS}}


class Backend:
    def __init__(self):
        self.records = {}
    def read(self, key):
        return self.records.get(key)
    def create(self, key, payload):
        if key in self.records:
            raise RuntimeError("exists")
        self.records[key] = payload


class ProductionWatchdogTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.api.active.return_value = False
        self.api.ancestor.return_value = True
        self.api.checkpoint.return_value = STATE
        self.backend = Backend()
        self.backend.create(record_key("receipt", KEY),
                            {"slot": KEY, "commit": SHA, "status": "committed"})
        self.backend.create(record_key("report", DAY),
                            {"date": DAY, "repos": STATE["repos"]})
        self.backend.create(record_key("ci", KEY),
                            {"slot": KEY, "commit": SHA, "run_id": 7, "run_attempt": 2})
        self.run = {"id": 7, "run_attempt": 2, "head_branch": "main",
                    "path": ".github/workflows/research.yml",
                    "event": "workflow_dispatch", "display_title": "Research discovery " + KEY}
        self.jobs = {"jobs": [{"name": "discover", "steps": [
            {"name": TEST_STEP, "conclusion": "success"}]}]}
        def get(path):
            if path == "actions/runs/7/attempts/2":
                return self.run
            if path == "actions/runs/7/attempts/2/jobs?per_page=100":
                return self.jobs
            self.fail("Unexpected API path " + path)
        self.api.get.side_effect = get

    def test_verified_slot_is_not_dispatched(self):
        self.assertTrue(verify_commit(self.api, self.backend, KEY, SHA))
        self.assertTrue(verify_ci(self.api, self.backend, KEY, SHA))
        self.assertEqual(recover(self.api, self.backend, SLOT + timedelta(hours=3), [SLOT]), [])
        self.api.dispatch.assert_not_called()

    def test_missing_or_incomplete_state_stays_unverified(self):
        for state in (None, dict(STATE, complete=False), dict(STATE, repos={})):
            with self.subTest(state=state):
                self.api.checkpoint.return_value = state
                self.assertFalse(verify_commit(self.api, self.backend, KEY, SHA))
        self.api.checkpoint.return_value = STATE
        self.backend.records.pop(record_key("report", DAY))
        self.assertFalse(verify_commit(self.api, self.backend, KEY, SHA))

    def test_wrong_run_branch_or_slot_does_not_verify(self):
        for key, value in [("head_branch", "feature"), ("display_title", "wrong"),
                           ("run_attempt", 1), ("path", ".github/workflows/other.yml"),
                           ("event", "pull_request")]:
            with self.subTest(key=key):
                previous = self.run[key]
                self.run[key] = value
                self.assertFalse(verify_ci(self.api, self.backend, KEY, SHA))
                self.run[key] = previous

    def test_wrong_test_step_or_failed_ci_stays_eligible(self):
        self.jobs["jobs"][0]["steps"][0]["conclusion"] = "failure"
        now = SLOT + timedelta(hours=3)
        self.assertEqual(recover(self.api, self.backend, now, [SLOT]), [KEY])
        self.assertEqual(self.backend.read(record_key("dispatch", KEY)),
                         {"slot": KEY, "status": "requested"})
        self.api.dispatch.assert_called_once_with(KEY, record_key("dispatch", KEY))

    def test_active_worker_and_dispatch_limit(self):
        self.backend.records.clear()
        now = SLOT + timedelta(hours=10)
        slots = [SLOT, SLOT + timedelta(hours=3)]
        self.api.active.return_value = True
        self.assertIsNone(recover(self.api, self.backend, now, slots))
        self.api.dispatch.assert_not_called()
        self.api.active.return_value = False
        self.assertEqual(recover(self.api, self.backend, now, slots), [KEY])
        self.api.dispatch.assert_called_once_with(KEY, record_key("dispatch", KEY))
        self.assertEqual(len(self.backend.records), 1)

    def test_delayed_scheduled_run_is_bound_to_created_slot(self):
        self.run.update(event="schedule", display_title="Research discovery automatic",
                        created_at="2026-12-17T16:30:00Z")
        self.assertTrue(verify_ci(self.api, self.backend, KEY, SHA))
        self.run["created_at"] = "2026-12-17T19:30:00Z"
        self.assertFalse(verify_ci(self.api, self.backend, KEY, SHA))

    def test_deployment_trigger_is_main_only_and_path_scoped(self):
        from pathlib import Path
        workflow = (Path(__file__).resolve().parents[1] /
                    ".github/workflows/recovery-watchdog.yml").read_text()
        self.assertIn("push:\n    branches: [main]\n    paths:", workflow)
        self.assertIn("      - production_watchdog.py", workflow)
        self.assertIn("github.ref == 'refs/heads/main'", workflow)
        self.assertIn("      actions: write", workflow)
        self.assertNotIn("pull_request_target:", workflow)

    def test_completion_chain_requires_successful_main_discovery(self):
        from pathlib import Path
        workflow = (Path(__file__).resolve().parents[1] /
                    ".github/workflows/recovery-watchdog.yml").read_text()
        self.assertIn("workflow_run:\n    workflows: [Research discovery]\n    branches: [main]", workflow)
        self.assertIn("github.event.workflow_run.conclusion == 'success'", workflow)
        self.assertIn("github.event.workflow_run.head_branch == 'main'", workflow)
        self.assertIn("github.event.workflow_run.event == 'workflow_dispatch'", workflow)
        self.assertIn("github.event.workflow_run.event == 'schedule'", workflow)

    def test_bounded_drain_stops_without_independent_verification(self):
        from unittest.mock import patch
        from production_watchdog import drain
        now = SLOT + timedelta(hours=4)
        self.api.wait_for_dispatch.return_value = True
        with patch("production_watchdog.recover", return_value=[KEY]) as requested, \
             patch("production_watchdog.verified_slot", return_value=False):
            result = drain(self.api, self.backend, now, [SLOT])
            self.assertEqual(result.status, 'unverified-receipt')
            self.assertEqual(result.blocked_slot, KEY)
            self.assertTrue(result.needs_recovery)
            self.assertEqual(result.recovered, ())
        requested.assert_called_once()

    def test_bounded_drain_verifies_each_slot_before_dispatching_next(self):
        from unittest.mock import patch
        from production_watchdog import drain
        second = SLOT + timedelta(hours=3)
        now = SLOT + timedelta(hours=8)
        self.api.wait_for_dispatch.return_value = True
        with patch("production_watchdog.recover", side_effect=[[KEY], [second.isoformat()], []]) as requested, \
             patch("production_watchdog.verified_slot", return_value=True) as verified:
            result = drain(self.api, self.backend, now, [SLOT, second])
        self.assertEqual(result.recovered, (KEY, second.isoformat()))
        self.assertEqual(result.status, "verified")
        self.assertFalse(result.needs_recovery)
        self.assertEqual(requested.call_count, 2)
        self.assertEqual(verified.call_count, 2)

    def test_drain_reports_deferral_without_claiming_verified(self):
        from production_watchdog import drain
        self.api.active.return_value = True
        result = drain(self.api, self.backend, SLOT + timedelta(hours=3), [SLOT])
        self.assertEqual(result.status, "deferred-active-worker")
        self.assertEqual(result.recovered, ())
        self.api.dispatch.assert_not_called()

    def test_drain_pending_or_failed_dispatch_is_not_success(self):
        from production_watchdog import drain
        from unittest.mock import patch
        self.api.wait_for_dispatch.return_value = False
        with patch("production_watchdog.recover", return_value=[KEY]):
            result = drain(self.api, self.backend, SLOT + timedelta(hours=3), [SLOT])
        self.assertEqual(result.status, "pending-or-failed-dispatch")
        self.assertTrue(result.needs_recovery)
        self.assertEqual(result.blocked_slot, KEY)

    def test_drain_budget_exhaustion_is_not_success(self):
        from production_watchdog import drain
        result = drain(self.api, self.backend, SLOT + timedelta(hours=3), [SLOT], budget=0)
        self.assertEqual(result.status, "budget-exhausted")
        self.assertTrue(result.needs_recovery)
        self.api.dispatch.assert_not_called()

    def test_drain_existing_verified_receipt_has_clean_terminal_status(self):
        from production_watchdog import drain
        result = drain(self.api, self.backend, SLOT + timedelta(hours=3), [SLOT])
        self.assertEqual(result.status, "verified")
        self.assertEqual(result.recovered, ())
        self.assertFalse(result.needs_recovery)
        self.api.dispatch.assert_not_called()

    def test_main_fails_on_unverified_terminal_result(self):
        from unittest.mock import patch
        from production_watchdog import DrainResult, main
        with patch.dict("os.environ", {"GITHUB_REF": "refs/heads/main", "GITHUB_TOKEN": "test"}), \
             patch("production_watchdog.GitHubAPI"), \
             patch("production_watchdog.GitHubRecoveryBackend"), \
             patch("production_watchdog.drain", return_value=DrainResult(
                 "unverified-receipt", (), KEY)):
            with self.assertRaisesRegex(RuntimeError, "Recovery incomplete"):
                main()

    def test_dispatch_wait_does_not_accept_old_completed_run(self):
        from production_watchdog import GitHubAPI
        api = GitHubAPI("test")
        api.pending = (KEY, {1})
        api.recent_dispatches = Mock(side_effect=[
            [{"id": 1, "status": "completed", "conclusion": "success"}],
            [{"id": 1, "status": "completed", "conclusion": "success"},
             {"id": 2, "status": "completed", "conclusion": "success"}],
        ])
        self.assertTrue(api.wait_for_dispatch(KEY, 30, clock=lambda: 0, sleep=lambda _: None))
