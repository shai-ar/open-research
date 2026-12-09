import unittest, tempfile
from pathlib import Path
from research_engine import run, REPOS, Deferred, fetch
from urllib.error import HTTPError

class EngineTests(unittest.TestCase):
    def test_resume(self):
        with tempfile.TemporaryDirectory() as root:
            calls=[]
            def fail(repo, token):
                calls.append(repo)
                if len(calls)==2: raise Deferred("limit")
                return []
            self.assertFalse(run(root,"fake",fail,"2026-12-09")["complete"])
            resumed=[]
            def ok(repo, token):
                resumed.append(repo)
                return []
            self.assertTrue(run(root,"fake",ok,"2026-12-09")["complete"])
            self.assertEqual(resumed,list(REPOS[1:]))
            run(root,"fake",lambda *a: self.fail("duplicate request"),"2026-12-09")
    def test_rate_limit_stops(self):
        calls=[]
        def opener(*a,**kw):
            calls.append(1)
            raise HTTPError("https://api.github.com",429,"limited",{},None)
        with self.assertRaises(Deferred):
            fetch(REPOS[0],"fake",opener=opener,sleep=lambda _: self.fail("unexpected retry"))
        self.assertEqual(len(calls),1)
    def test_server_retry_bounded(self):
        calls=[]
        def opener(*a,**kw):
            calls.append(1)
            raise HTTPError("https://api.github.com",503,"unavailable",{},None)
        with self.assertRaises(Deferred):
            fetch(REPOS[0],"fake",opener=opener,sleep=lambda _: None)
        self.assertEqual(len(calls),3)

if __name__=="__main__": unittest.main()
