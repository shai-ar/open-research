import base64
import io
import json
import unittest
from urllib.error import HTTPError
from github_recovery_backend import GitHubRecoveryBackend
from recovery_publication import publish

class BackendTests(unittest.TestCase):
    def test_roundtrip(self):
        records = {}
        writes = []
        def opener(req, timeout):
            self.assertEqual(timeout, 20)
            if req.method == "GET":
                self.assertEqual(req.get_header("Cache-control"), "no-cache")
                if not records:
                    raise HTTPError(req.full_url, 404, "absent", {}, None)
                return io.BytesIO(json.dumps(records).encode())
            body = json.loads(req.data)
            self.assertNotIn("sha", body)
            self.assertEqual(body["branch"], "test")
            writes.append(body)
            records["content"] = body["content"]
            return io.BytesIO(b"{}")
        backend = GitHubRecoveryBackend("test-token", "test", opener)
        publish("day", {"x": 1}, backend.read, backend.create)
        publish("day", {"x": 1}, backend.read, backend.create)
        self.assertEqual(len(writes), 1)
        self.assertEqual(json.loads(base64.b64decode(records["content"])), {"x": 1})

    def test_forbidden(self):
        def opener(req, timeout):
            raise HTTPError(req.full_url, 403, "forbidden", {}, None)
        backend = GitHubRecoveryBackend("test-token", opener=opener)
        with self.assertRaises(HTTPError) as ctx:
            backend.read("day")
        self.assertEqual(ctx.exception.code, 403)

    def test_invalid_key(self):
        backend = GitHubRecoveryBackend("test-token", opener=lambda *a, **k: self.fail("network call"))
        with self.assertRaises(ValueError):
            backend.read("../escape")
