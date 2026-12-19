"""Independently verify and recover repository-owned discovery slots."""
import base64
from dataclasses import dataclass
import json
import os
import time
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from execution_hooks import assess
from github_recovery_backend import GitHubRecoveryBackend, STATE_BRANCH
from recovery_watchdog import reconcile, record_key
from research_engine import REPOS
from research_slots import latest_slot, scheduled_slots

REPO_API = "https://api.github.com/repos/shai-ar/open-research/"
WORKFLOW = "research.yml"
WORKFLOW_PATH = ".github/workflows/" + WORKFLOW
ACTIVE = ("queued", "in_progress", "waiting", "requested", "pending")
TEST_STEP = "Verify checked-out recovery code"


class GitHubAPI:
    def __init__(self, token, opener=urlopen):
        self.token = token
        self.opener = opener

    def request(self, path, body=None):
        req = Request(REPO_API + path,
                      data=None if body is None else json.dumps(body).encode(),
                      headers={"Authorization": "Bearer " + self.token,
                               "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28",
                               "Content-Type": "application/json"},
                      method="GET" if body is None else "POST")
        with self.opener(req, timeout=20) as response:
            data = response.read()
            return json.loads(data) if data else None

    def get(self, path):
        return self.request(path)

    def active(self):
        for status in ACTIVE:
            query = urlencode({"branch": "main", "status": status, "per_page": 1})
            if self.get(f"actions/workflows/{WORKFLOW}/runs?{query}")["workflow_runs"]:
                return True
        return False

    def recent_dispatches(self, slot):
        query = urlencode({"branch": "main", "event": "workflow_dispatch", "per_page": 50})
        runs = self.get(f"actions/workflows/{WORKFLOW}/runs?{query}")["workflow_runs"]
        return [run for run in runs if run.get("display_title") == f"Research discovery {slot}"]

    def dispatch(self, slot, key):
        # The intent lives on the data branch; GitHub workflow dispatch is
        # at-least-once. The serial worker deduplicates all durable effects.
        previous = {run["id"] for run in self.recent_dispatches(slot)}
        self.request(f"actions/workflows/{WORKFLOW}/dispatches",
                     {"ref": "main", "inputs": {"recovery_slot": slot}})
        self.pending = (slot, previous)

    def wait_for_dispatch(self, slot, timeout, *, clock=time.monotonic, sleep=time.sleep):
        """Observe the newly dispatched run, never confuse a prior run with it."""
        identity, previous = self.pending
        if identity != slot:
            raise RuntimeError("Dispatch acknowledgement identity mismatch")
        deadline = clock() + timeout
        while clock() < deadline:
            runs = [run for run in self.recent_dispatches(slot) if run["id"] not in previous]
            if len(runs) > 1:
                return False
            if runs and runs[0].get("status") == "completed":
                return runs[0].get("conclusion") == "success"
            sleep(min(5, max(0, deadline - clock())))
        return False

    def ancestor(self, sha):
        try:
            response = self.get(f"compare/{sha}...{STATE_BRANCH}")
        except HTTPError as exc:
            if exc.code == 404:
                return False
            raise
        return response.get("status") in ("identical", "ahead")

    def checkpoint(self, day, sha):
        try:
            data = self.get("contents/state/" + day + ".json?" + urlencode({"ref": sha}))
        except HTTPError as exc:
            if exc.code == 404:
                return None
            raise
        return json.loads(base64.b64decode(data["content"]))


def verify_commit(api, backend, slot, sha):
    """Match the exact day's checkpoint, repository coverage and report."""
    day = datetime.fromisoformat(slot).date().isoformat()
    if not api.ancestor(sha):
        return False
    state = api.checkpoint(day, sha)
    if (not isinstance(state, dict) or state.get("date") != day or
        state.get("complete") is not True or not isinstance(state.get("repos"), dict) or
        set(state["repos"]) != set(REPOS) or
        any(not isinstance(items, list) for items in state["repos"].values())):
        return False
    return backend.read(record_key("report", day)) == {"date": day, "repos": state["repos"]}


def verify_ci(api, backend, slot, sha):
    """Check the producing run attempt's code-test step, not CI on data SHA."""
    evidence = backend.read(record_key("ci", slot))
    if (not isinstance(evidence, dict) or evidence.get("slot") != slot or
        evidence.get("commit") != sha or
        any(type(evidence.get(k)) is not int or evidence[k] <= 0
            for k in ("run_id", "run_attempt"))):
        return False
    run_id, attempt = evidence["run_id"], evidence["run_attempt"]
    path = f"actions/runs/{run_id}/attempts/{attempt}"
    try:
        run = api.get(path)
        if (run.get("id") != run_id or run.get("run_attempt") != attempt or
            run.get("head_branch") != "main" or
            run.get("path", "").split("@")[0] != WORKFLOW_PATH or
            run.get("event") not in ("schedule", "workflow_dispatch")):
            return False
        title = run.get("display_title")
        if run["event"] == "workflow_dispatch" and title == f"Research discovery {slot}":
            pass
        elif title == "Research discovery automatic":
            if latest_slot(datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))).isoformat() != slot:
                return False
        else:
            return False
        jobs = api.get(path + "/jobs?per_page=100")["jobs"]
    except HTTPError as exc:
        if exc.code == 404:
            return False
        raise
    return any(job.get("name") == "discover" and
               any(step.get("name") == TEST_STEP and step.get("conclusion") == "success"
                   for step in job.get("steps", [])) for job in jobs)


def recover(api, backend, now, slots):
    """Avoid filling GitHub's single pending production concurrency slot.

    An active worker defers dispatch. Otherwise persist and dispatch at most one
    overdue slot; retries re-evaluate the independent evidence first.
    """
    if api.active():
        return None
    for slot in slots:
        identity = slot.isoformat()
        overdue = reconcile([slot], now, backend,
                            lambda sha: verify_commit(api, backend, identity, sha),
                            lambda sha: verify_ci(api, backend, identity, sha),
                            api.dispatch)
        if overdue:
            return overdue
    return []


def verified_slot(api, backend, identity, now):
    receipt = backend.read(record_key("receipt", identity))
    return assess(receipt, identity, now,
                  lambda sha: verify_commit(api, backend, identity, sha),
                  lambda sha: verify_ci(api, backend, identity, sha)) == "ci_verified"


@dataclass(frozen=True)
class DrainResult:
    status: str
    recovered: tuple[str, ...]
    blocked_slot: str | None = None

    @property
    def needs_recovery(self):
        return self.status not in {"verified", "deferred-active-worker"}


def drain(api, backend, now, slots, *, max_runs=6, budget=480, clock=time.monotonic):
    """Bounded serial catch-up with explicit verification/deferral/failure status.

    Only "verified" means every supplied slot was independently verified.
    An active worker defers dispatch without claiming the backlog is clear.
    """
    slots = list(slots)
    deadline = clock() + budget
    recovered = []
    for _ in range(max_runs):
        if not slots:
            return DrainResult("verified", tuple(recovered))
        if deadline - clock() < 15:
            return DrainResult("budget-exhausted", tuple(recovered))
        requested = recover(api, backend, now, slots)
        if requested is None:
            return DrainResult("deferred-active-worker", tuple(recovered))
        if not requested:
            return DrainResult("verified", tuple(recovered))
        slot = requested[0]
        if not api.wait_for_dispatch(slot, min(120, max(0, deadline - clock()))):
            return DrainResult("pending-or-failed-dispatch", tuple(recovered), slot)
        if not verified_slot(api, backend, slot, now):
            return DrainResult("unverified-receipt", tuple(recovered), slot)
        recovered.append(slot)
        slots = [candidate for candidate in slots if candidate.isoformat() != slot]
        print("Verified recovery:", slot, flush=True)
    return DrainResult("budget-exhausted" if slots else "verified", tuple(recovered))


def main():
    if os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise RuntimeError("Watchdog may only dispatch from main")
    token = os.environ["GITHUB_TOKEN"]
    api = GitHubAPI(token)
    # A missing branch or an inaccessible workflow must fail, not look like
    # every receipt has disappeared.
    api.get("branches/" + STATE_BRANCH)
    api.get(f"actions/workflows/{WORKFLOW}")
    now = datetime.now(timezone.utc)
    slots = scheduled_slots(now - timedelta(days=7), now - timedelta(hours=2))
    result = drain(api, GitHubRecoveryBackend(token), now, slots)
    print("Recovery status:", result.status, "verified recoveries:", list(result.recovered),
          "blocked slot:", result.blocked_slot, flush=True)
    if result.needs_recovery:
        raise RuntimeError(f"Recovery incomplete: {result.status}; slot={result.blocked_slot}")


if __name__ == "__main__":
    main()
