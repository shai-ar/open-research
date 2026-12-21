import copy
import unittest
from unittest.mock import patch
from tools import engineering_backlog as q

HEAD="a"*40
BRANCH="research/fixture"
LANE=q.Lane(BRANCH,"",{})
PATH=q.RESEARCH
STEP=q.COMMON[PATH]["test"][0]

def pr(sha=HEAD, draft=False, repo=q.REPO):
    return {"number":40,"state":"open","draft":draft,"merged":False,
            "base":{"ref":"main","repo":{"full_name":q.REPO}},
            "head":{"sha":sha,"ref":BRANCH,"repo":{"full_name":repo}}}

def run(id=1,path=PATH,attempt=1,conclusion="success",status="completed",head=HEAD):
    return {"id":id,"path":path,"head_sha":head,"head_branch":BRANCH,
            "head_repository":{"full_name":q.REPO},"event":"pull_request",
            "run_attempt":attempt,"status":status,"conclusion":conclusion}

def job(name,steps,conclusion="success"):
    return {"name":name,"status":"completed","conclusion":conclusion,
            "steps":[{"name":n,"status":"completed","conclusion":c} for n,c in steps]}

def jobs(path):
    return [job(n,[(s,"success") for s in steps]) for n,steps in q.COMMON[path].items()]

class Fake:
    def __init__(self):
        self.pr=pr()
        self.runs=[run(),run(2,q.WORKSPACE)]
        self.jobs={1:jobs(PATH),2:jobs(q.WORKSPACE)}
        self.reviews=[]
        self.retries=[]
        self.fresh=None
        self.pr_reads=0
    def get(self,path):
        if path.startswith("pulls?"):
            return [self.pr,{"number":99}]
        if path=="pulls/40":
            self.pr_reads+=1
            if self.pr_reads>1 and self.fresh is not None:
                return copy.deepcopy(self.fresh)
            return copy.deepcopy(self.pr)
        if path.startswith("pulls/40/reviews"):
            return self.reviews
        if path.startswith("actions/runs?"):
            return {"total_count":len(self.runs),"workflow_runs":copy.deepcopy(self.runs)}
        id=int(path.split("/")[2])
        if "/jobs?" in path:
            return {"total_count":len(self.jobs[id]),"jobs":copy.deepcopy(self.jobs[id])}
        return copy.deepcopy(next(r for r in self.runs if r["id"]==id))
    def retry_failed(self,id):
        self.retries.append(id)

class BacklogTests(unittest.TestCase):
    def plan(self,api):
        return q.plan_lane(api,40,LANE)
    def test_exact_head_and_required_step(self):
        a=Fake()
        self.assertEqual(self.plan(a)["state"],"human-review-required")
        a.jobs[1][0]["steps"][0]["conclusion"]="skipped"
        self.assertEqual(self.plan(a)["state"],"evidence-incomplete")
        a.runs[0]["head_sha"]="b"*40
        self.assertEqual(self.plan(a)["checks"][0]["state"],"missing")
    def test_newer_pending_not_hidden_by_green(self):
        a=Fake()
        a.runs.append(run(3,status="queued",conclusion=None))
        self.assertEqual(self.plan(a)["state"],"ci-pending")
    def test_startup_only_retry_and_max_attempt(self):
        a=Fake()
        a.runs[0]["conclusion"]="failure"
        a.jobs[1]=[job("test",[("Set up job","failure"),(STEP,"skipped")],"failure")]
        self.assertEqual(self.plan(a)["state"],"infrastructure-retry-eligible")
        with patch.object(q,"LANES",{40:LANE}):
            report=q.reconcile(a,False)
            self.assertIsNone(report["action"])
            self.assertEqual(report["unmanaged"],[{"pr":99,"state":"enrollment-required"}])
            self.assertEqual(q.reconcile(a,True)["action"]["state"],"retry-requested-not-verified")
        self.assertEqual(a.retries,[1])
        a.runs[0]["run_attempt"]=2
        self.assertEqual(self.plan(a)["state"],"code-or-dependency-blocked")
    def test_never_retry_code_failure_or_external_branch(self):
        a=Fake()
        a.runs[0]["conclusion"]="failure"
        a.jobs[1]=[job("test",[("Set up job","success"),(STEP,"failure")],"failure")]
        with patch.object(q,"LANES",{40:LANE}):
            self.assertIsNone(q.reconcile(a,True)["action"])
        self.assertEqual(a.retries,[])
        a.pr["head"]["repo"]["full_name"]="other/repo"
        self.assertEqual(self.plan(a)["state"],"out-of-scope-or-closed")
    def test_changed_head_before_write(self):
        a=Fake()
        a.runs[0]["conclusion"]="startup_failure"
        a.jobs[1]=[job("test",[],"startup_failure")]
        a.fresh=pr("b"*40)
        with patch.object(q,"LANES",{40:LANE}):
            self.assertIsNone(q.reconcile(a,True)["action"])
        self.assertEqual(a.retries,[])
    def test_draft_and_human_review_not_merge(self):
        a=Fake()
        a.pr["draft"]=True
        self.assertEqual(self.plan(a)["state"],"draft-runtime-gate")
        a.pr["draft"]=False
        def review(commit, state="APPROVED",kind="User"):
            return {"id":1,"user":{"login":"reviewer","type":kind},
                    "author_association":"MEMBER","state":state,"commit_id":commit}
        for entry in (review("b"*40),review(HEAD,kind="Bot")):
            a.reviews=[entry]
            self.assertEqual(self.plan(a)["state"],"human-review-required")
        a.reviews=[review(HEAD)]
        self.assertEqual(self.plan(a)["state"],"human-approved-exact-head")
        a.reviews=[review(HEAD,"CHANGES_REQUESTED")]
        self.assertEqual(self.plan(a)["state"],"changes-requested")
    def test_pending_blocks_retry_and_missing_is_not_success(self):
        a=Fake()
        a.runs[0]["conclusion"]="startup_failure"
        a.jobs[1]=[job("test",[],"startup_failure")]
        a.runs[1]["status"]="queued"
        with patch.object(q,"LANES",{40:LANE}):
            self.assertIsNone(q.reconcile(a,True)["action"])
        self.assertEqual(a.retries,[])
        a.runs=[]
        self.assertEqual(self.plan(a)["state"],"evidence-incomplete")

if __name__=="__main__":
    unittest.main()
