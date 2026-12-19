"""GitHub Contents API adapter for immutable recovery records."""
import base64
import json
import re
from urllib.request import Request, urlopen
from urllib.error import HTTPError

STATE_BRANCH = "research-state"

class GitHubRecoveryBackend:
    def __init__(self, token, branch=STATE_BRANCH, opener=urlopen):
        self.token = token
        self.branch = branch
        self.opener = opener

    def request(self, key, method, body=None):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", key):
            raise ValueError("Invalid recovery key")
        from urllib.parse import urlencode
        url = "https://api.github.com/repos/shai-ar/open-research/contents/state/recovery/" + key + ".json"
        if method == "GET":
            url += "?" + urlencode({"ref": self.branch})
        req = Request(url, data=None if body is None else json.dumps(body).encode(), method=method,
                      headers={"Authorization": "Bearer " + self.token, "Accept": "application/vnd.github+json",
                               "Content-Type": "application/json", "X-GitHub-Api-Version": "2022-11-28"})
        if method == "GET":
            req.add_header("Cache-Control", "no-cache")
        with self.opener(req, timeout=20) as response:
            return json.load(response)

    def read(self, key):
        try:
            result = self.request(key, "GET")
        except HTTPError as exc:
            if exc.code == 404:
                exc.close()
                return None
            raise
        return json.loads(base64.b64decode(result["content"]))

    def create(self, key, payload):
        encoded = base64.b64encode(json.dumps(payload, sort_keys=True, allow_nan=False).encode()).decode()
        # No blob SHA: existing files cannot be overwritten by this request.
        self.request(key, "PUT", {"message": "Publish recovery record " + key,
                                  "content": encoded, "branch": self.branch})

