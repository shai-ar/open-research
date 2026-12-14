import unittest
from checkpoint_evidence import verify_checkpoint

class EvidenceTests(unittest.TestCase):
    def test_evidence(self):
        day = "2026-12-14"
        state = {"date": day, "complete": True, "repos": {}}
        sha = "a"*40
        for ancestor, actual, expected in [(True,state,True),(False,state,False),(True,None,False),(True,dict(state,complete=False),False),(True,dict(state,repos={"wrong":[]}),False)]:
            with self.subTest(ancestor=ancestor,actual=actual):
                self.assertEqual(verify_checkpoint(day,sha,state,lambda p,r: actual,lambda r: ancestor),expected)
    def test_invalid_revision(self):
        self.assertFalse(verify_checkpoint("2026-12-14","main",{},lambda *a: self.fail("read"),lambda *a: self.fail("ancestry")))
