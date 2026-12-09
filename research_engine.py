"""Bounded, resumable GitHub issue discovery; candidates are not verified contributions."""
import json, os, time, tempfile, hashlib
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

class Deferred(Exception): pass

def fetch(repo, token, opener=urlopen, sleep=time.sleep, clock=time.time):
    url = "https://api.github.com/repos/" + repo + "/issues?" + urlencode({"state":"open","sort":"updated","per_page":20})
    req = Request(url, headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","User-Agent":"open-research"})
    for attempt in range(3):
        try:
            with opener(req, timeout=20) as response:
                return json.load(response)
        except HTTPError as e:
            if e.code in (403,429):
                raise Deferred("Rate limit or forbidden; defer remaining requests") from e
            if e.code not in (500,502,503,504): raise
            delay = max(2**attempt, int(e.headers.get("Retry-After","0"))) if e.headers.get("Retry-After","0").isdigit() else 60
        except (URLError, TimeoutError):
            delay = 2**attempt
        if attempt == 2 or delay > 30: raise Deferred("Transient failure; retry in later run")
        sleep(delay)

def run(root, token, getter=fetch, day=None):
    day = day or datetime.now(ZoneInfo("Europe/Amsterdam")).date().isoformat()
    path = Path(root)/"state"/(day+".json")
    state = json.loads(path.read_text()) if path.exists() else {"date":day,"repos":{}}
    for repo in REPOS:
        if repo in state["repos"]: continue
        try:
            items = getter(repo,token)
        except Deferred as e:
            state["blocker"] = str(e)
            atomic(path,state)
            break
        state["repos"][repo] = [{"url":i["html_url"],"title":i["title"],"updated_at":i["updated_at"],"assigned":bool(i.get("assignees"))} for i in items if "pull_request" not in i]
        state.pop("blocker",None)
        atomic(path,state)
    state["complete"] = len(state["repos"]) == len(REPOS)
    atomic(path,state)
    return state

if __name__ == "__main__":
    run(".",os.environ["GITHUB_TOKEN"])
