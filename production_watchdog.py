"""Independently verify and recover repository-owned discovery slots."""
import base64
import json
import os
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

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

    def dispatch(self, slot, key):
        # The intent lives on the data branch; GitHub workflow dispatch is
        # at-least-once. The serial worker deduplicates all durable effects.
        self.request(f"actions/workflows/{WORKFLOW}/dispatches",
                     {"ref": "main", "inputs": {"recovery_slot": slot}})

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
        return []
    for slot in slots:
        identity = slot.isoformat()
        overdue = reconcile([slot], now, backend,
                            lambda sha: verify_commit(api, backend, identity, sha),
                            lambda sha: verify_ci(api, backend, identity, sha),
                            api.dispatch)
        if overdue:
            return overdue
    return []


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
    print("Requested recovery:", recover(api, GitHubRecoveryBackend(token), now, slots))


if __name__ == "__main__":
    main()
