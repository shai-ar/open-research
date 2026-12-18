"""Bounded, resumable GitHub issue discovery; candidates are not verified contributions."""
import json, os, time, tempfile, subprocess
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from datetime import datetime
from zoneinfo import ZoneInfo

REPOS = ("modelcontextprotocol/python-sdk", "vllm-project/vllm", "ray-project/ray", "pytorch/pytorch")
def atomic(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        json.dump(value, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)

class Deferred(Exception):
    def __init__(self, message, retry_at=0):
        super().__init__(message)
        self.retry_at = retry_at

def cooldown(headers, now):
    deadlines = [now + 60]
    retry = headers.get("Retry-After", "")
    try:
        deadlines.append(now + int(retry))
    except ValueError:
        try:
            deadlines.append(parsedate_to_datetime(retry).timestamp())
        except (ValueError, TypeError, OverflowError):
            pass
    if headers.get("X-RateLimit-Remaining") == "0":
        try:
            deadlines.append(float(headers.get("X-RateLimit-Reset", "0")))
        except ValueError:
            pass
    return max(deadlines)

def fetch(repo, token, opener=urlopen, sleep=time.sleep, clock=time.time):
    url = "https://api.github.com/repos/" + repo + "/issues?" + urlencode({"state":"open","sort":"updated","per_page":20})
    req = Request(url, headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","User-Agent":"open-research"})
    for attempt in range(3):
        try:
            with opener(req, timeout=20) as response:
                return json.load(response)
        except HTTPError as e:
            if e.code in (403,429):
                raise Deferred("Rate limit or forbidden; defer remaining requests", cooldown(e.headers, clock())) from e
            if e.code not in (500,502,503,504): raise
            delay = max(2**attempt, int(e.headers.get("Retry-After","0"))) if e.headers.get("Retry-After","0").isdigit() else 60
        except (URLError, TimeoutError):
            delay = 2**attempt
        if attempt == 2 or delay > 30: raise Deferred("Transient failure; retry in later run")
        sleep(delay)

def run(root, token, getter=fetch, day=None, clock=time.time, persist=lambda: None):
    day = day or datetime.now(ZoneInfo("Europe/Amsterdam")).date().isoformat()
    path = Path(root)/"state"/(day+".json")
    state = json.loads(path.read_text()) if path.exists() else {"date":day,"repos":{}}
    # A rate-limit deadline survives Amsterdam midnight and process restarts.
    now = clock()
    for previous in path.parent.glob("????-??-??.json"):
        if previous.name > path.name:
            continue
        checkpoint = json.loads(previous.read_text())
        if checkpoint.get("retry_at", 0) > now:
            return state
    if state.get("retry_at", 0) > now:
        return state
    for repo in REPOS:
        if repo in state["repos"]: continue
        try:
            items = getter(repo,token)
        except Deferred as e:
            state["blocker"] = str(e)
            state["retry_at"] = e.retry_at
            state["complete"] = False
            atomic(path,state)
            persist()
            break
        state["repos"][repo] = [{"url":i["html_url"],"title":i["title"],"updated_at":i["updated_at"],"assigned":bool(i.get("assignees"))} for i in items if "pull_request" not in i]
        state.pop("blocker",None)
        state.pop("retry_at",None)
        state["complete"] = len(state["repos"]) == len(REPOS)
        atomic(path,state)
        persist()
    state["complete"] = len(state["repos"]) == len(REPOS)
    atomic(path,state)
    return state

def publish_stage(root=None, expected_branch=None):
    # Fail closed: never fetch the next repository until the checkpoint is pushed.
    def git(*args):
        return subprocess.run(["git", *args], check=True, timeout=45, cwd=root)
    if expected_branch is not None:
        branch = subprocess.run(["git", "symbolic-ref", "--short", "HEAD"],
                                check=True, capture_output=True, text=True,
                                timeout=45, cwd=root).stdout.strip()
        if branch != expected_branch:
            raise RuntimeError("Refusing to publish outside the state branch")
    git("add", "state/")
    changed = subprocess.run(["git", "diff", "--cached", "--quiet"], timeout=45, cwd=root)
    if changed.returncode not in (0, 1):
        changed.check_returncode()
    if changed.returncode == 1:
        git("commit", "-m", "Checkpoint research stage")
    def read(*args):
        return subprocess.run(["git", *args], check=True, timeout=45,
                              capture_output=True, text=True, cwd=root).stdout.strip()
    local = read("rev-parse", "HEAD")
    upstream = read("rev-parse", "--symbolic-full-name", "@{upstream}")
    if not upstream.startswith("refs/remotes/origin/"):
        raise RuntimeError("Unexpected checkpoint upstream")
    target = "refs/heads/" + upstream.removeprefix("refs/remotes/origin/")
    if expected_branch is not None and target != "refs/heads/" + expected_branch:
        raise RuntimeError("Refusing to push outside the state branch")
    def published():
        return read("ls-remote", "--exit-code", "origin", target).split() == [local, target]
    if published():
        return
    try:
        git("push", "origin", "HEAD:" + target)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        if not published():
            raise
    if not published():
        raise RuntimeError("Checkpoint remote readback mismatch")

def prepare_state(root, branch):
    """Fetch state from a non-code branch; never execute files from that branch."""
    if branch != "research-state":
        raise ValueError("Unexpected state branch")
    subprocess.run(["git", "fetch", "origin", f"refs/heads/{branch}:refs/remotes/origin/{branch}"],
                   check=True, timeout=45)
    subprocess.run(["git", "worktree", "add", "-b", branch, str(root), f"origin/{branch}"],
                   check=True, timeout=45)
    subprocess.run(["git", "branch", "--set-upstream-to", f"origin/{branch}", branch],
                   check=True, timeout=45, cwd=root)


if __name__ == "__main__":
    recovery_slot = os.environ.get("RECOVERY_SLOT", "")
    fault = os.environ.get("RECOVERY_FAULT", "") or "none"
    if fault not in ("none", "after_stage", "after_report"):
        raise ValueError("Invalid recovery fault phase")
    if fault != "none" and (os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
                            or not recovery_slot
                            or os.environ.get("PUBLISH_COMPLETION") != "1"):
        raise ValueError("Fault injection requires explicit manual recovery slot")
    def inject(phase):
        if fault == phase:
            raise RuntimeError("Intentional recovery fault: " + phase)
    recovery_day = None
    if recovery_slot:
        from research_slots import latest_slot
        parsed = datetime.fromisoformat(recovery_slot)
        if parsed.utcoffset() is None or latest_slot(parsed).isoformat() != recovery_slot:
            raise ValueError("Invalid canonical recovery slot")
        recovery_day = parsed.astimezone(ZoneInfo("Europe/Amsterdam")).date().isoformat()
    if os.environ.get("PUBLISH_COMPLETION") == "1":
        slot = recovery_slot or os.environ["RESEARCH_SLOT"]
        if not recovery_slot:
            from research_slots import latest_slot
            from urllib.request import Request, urlopen
            request = Request("https://api.github.com/repos/shai-ar/open-research/actions/runs/" + slot,
                              headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                                       "Accept": "application/vnd.github+json"})
            with urlopen(request, timeout=20) as response:
                created = json.load(response)["created_at"]
            slot = latest_slot(datetime.fromisoformat(created.replace("Z", "+00:00"))).isoformat()
        recovery_day = datetime.fromisoformat(slot).astimezone(ZoneInfo("Europe/Amsterdam")).date().isoformat()
    state_root = Path(".")
    publishing = os.environ.get("PUBLISH_STAGES") == "1"
    if publishing or os.environ.get("PUBLISH_COMPLETION") == "1":
        from github_recovery_backend import STATE_BRANCH
        if not publishing:
            raise ValueError("Completion requires durable stage publication")
        state_root = Path(os.environ["RUNNER_TEMP"]) / "research-state-worktree"
        prepare_state(state_root, STATE_BRANCH)
    def persist():
        if publishing:
            publish_stage(state_root, STATE_BRANCH)
            inject("after_stage")
    result = run(state_root,os.environ["GITHUB_TOKEN"], day=recovery_day, persist=persist)
    if publishing and (state_root / "state" / (result["date"] + ".json")).exists():
        persist()

    if not result.get("complete", False):
        raise SystemExit("Discovery incomplete; durable checkpoint retained for recovery")

    if os.environ.get("PUBLISH_COMPLETION") == "1":
        from github_recovery_backend import GitHubRecoveryBackend
        from recovery_store import RecoveryStore
        from research_completion import complete
        revision = subprocess.run(["git", "log", "-1", "--format=%H", "--",
                                   "state/" + result["date"] + ".json"],
                                  check=True, capture_output=True, text=True, timeout=45, cwd=state_root).stdout.strip()
        from checkpoint_evidence import verify_checkpoint
        def git_read(*args):
            return subprocess.run(["git", *args], check=True, capture_output=True,
                                  text=True, timeout=45, cwd=state_root).stdout.strip()
        git_read("fetch", "origin", STATE_BRANCH)
        remote = git_read("rev-parse", "FETCH_HEAD")
        def ancestor(sha):
            return subprocess.run(["git", "merge-base", "--is-ancestor", sha, remote],
                                  timeout=45, cwd=state_root).returncode == 0
        def read_at(path, sha):
            return json.loads(git_read("show", sha + ":" + path))
        if not verify_checkpoint(result["date"], revision, result, read_at, ancestor):
            raise RuntimeError("Remote checkpoint evidence mismatch")
        complete(result, slot, revision,
                 RecoveryStore(Path(os.environ["RUNNER_TEMP"]) / "research-recovery.db"),
                 GitHubRecoveryBackend(os.environ["GITHUB_TOKEN"]),
                 run_info={"run_id": int(os.environ["GITHUB_RUN_ID"]),
                           "run_attempt": int(os.environ["GITHUB_RUN_ATTEMPT"])},
                 after_report=lambda: inject("after_report"))


