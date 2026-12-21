"""Read-only planning and bounded, exact-head CI recovery for owned PR lanes.

This deliberately cannot merge PRs, deploy, edit branches, or submit upstream.
A GitHub run attempt is the durable retry counter; at most one retry per run.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

REPO = "shai-ar/open-research"
API = f"https://api.github.com/repos/{REPO}/"
SHA = re.compile(r"[a-f0-9]{40}\Z")
RESEARCH = ".github/workflows/research.yml"
WORKSPACE = ".github/workflows/workspace-integration.yml"
COMMON = {
    RESEARCH: {"test": ("Run python3 -m unittest discover -s tests -v",
                        "Run python3 -m unittest -v test_execution_hooks")},
    WORKSPACE: {"sync": ("Run python3 -m unittest discover -s tests -p test_workspace_sync.py -v",
                         "Run python3 tools/sync_workspace.py \"$RUNNER_TEMP/workspace\"")},
}
ACTIVE = {"queued", "in_progress", "waiting", "requested", "pending"}
INFRA = {"startup_failure", "cancelled", "timed_out", "failure"}
SETUP = {"Set up job", "Complete job"}
MAX_RETRY_ATTEMPT = 2


@dataclass(frozen=True)
class Lane:
    branch: str
    gate: str
    extra: dict


LANES = {
    12: Lane("contribution/vllm-shard-integrity", "Native loader, accelerated backend and inference", {
        ".github/workflows/vllm-shard-index.yml": {
            "regression": ("Run python3 experiments/test_strict_safetensors_index.py -v",),
            "runtime": ("Load genuine indexed safetensors and audit completeness",),
            "native-release-cpu": ("Verify native CPU checkpoint loader and unconstrained inference",)}}),
    13: Lane("contribution/ray-producer-failure", "Full distributed Data metadata reconstruction", {
        ".github/workflows/ray-metadata-failure.yml": {
            "regression": ("Run python3 experiments/ray_metadata_failure.py -v",),
            "runtime (candidate)": ("Exercise actual metadata-bearing producer tasks",
                                    "Run pinned upstream lineage routing and reconstruction unit suite",
                                    "Exercise live isolated Ray Core worker-node loss and reconstruction"),
            "runtime (base)": ("Exercise actual metadata-bearing producer tasks",)}}),
    17: Lane("contribution/vllm-streaming-json", "Exact upstream native CPU, actual xLAM inference and maintainer coordination", {
        ".github/workflows/vllm-xlam-streaming.yml": {
            "regression": ("Run python3 experiments/test_xlam_structural_stream.py -v",),
            "runtime": ("Stream actual token IDs and serialize pinned Pydantic DTOs",),
            "http-sse": ("Verify actual xLAM tokenizer and stream synthetic engine outputs over localhost HTTP",),
            "native-release-cpu": ("Run full native vLLM release server with tiny CPU model",)}}),
    38: Lane("contribution/mcp-paginated-schema-validation", "Native MCP fix and maintainer coordination", {
        ".github/workflows/mcp-pagination-schema.yml": {
            "runtime": ("Run real in-memory client/server round trips",)}}),
    40: Lane("research/agent-tool-integrity-benchmark", "", {}),
    41: Lane("legal-hygiene-notices", "", {}),
    42: Lane("research/delivery-evidence-2026-12-20-xlam", "", {}),
    43: Lane("research/engineering-backlog-reconciler", "", {
        ".github/workflows/engineering-backlog.yml": {
            "verify": ("Run python3 -m unittest discover -s tests -p test_engineering_backlog.py -v",
                       "Read-only reconciliation of live managed backlog")}}),
}


class GitHub:
    def __init__(self, token, opener=urlopen):
        self.token=token
        self.opener=opener

    def request(self,path,post=False):
        if not path or path.startswith(("/", "http")) or ".." in path:
            raise ValueError("relative GitHub endpoint required")
        req=Request(API+path, data=b"" if post else None,
                    method="POST" if post else "GET",
                    headers={"Authorization":"Bearer "+self.token,
                             "Accept":"application/vnd.github+json",
                             "X-GitHub-Api-Version":"2022-11-28",
                             "Cache-Control":"no-cache"})
        with self.opener(req,timeout=20) as response:
            payload=response.read(12_000_001)
        if len(payload)>12_000_000:
            raise RuntimeError("API response limit exceeded")
        return json.loads(payload) if payload else None

    def get(self,path):
        return self.request(path)

    def retry_failed(self,run_id):
        if type(run_id) is not int or run_id<=0:
            raise ValueError("positive run ID required")
        return self.request(f"actions/runs/{run_id}/rerun-failed-jobs",post=True)


def valid_pr(pr,number,lane):
    return (pr.get("number")==number and pr.get("state")=="open"
            and pr.get("base",{}).get("ref")=="main"
            and (pr.get("base",{}).get("repo") or {}).get("full_name")==REPO
            and pr.get("head",{}).get("ref")==lane.branch
            and (pr.get("head",{}).get("repo") or {}).get("full_name")==REPO
            and isinstance(pr["head"].get("sha"),str) and SHA.fullmatch(pr["head"]["sha"]))


def valid_run(run,head,lane,path):
    return (type(run.get("id")) is int and run["id"]>0
            and run.get("head_sha")==head and run.get("head_branch")==lane.branch
            and (run.get("head_repository") or {}).get("full_name")==REPO
            and run.get("event")=="pull_request"
            and run.get("path","").split("@")[0]==path
            and type(run.get("run_attempt")) is int and run["run_attempt"]>0)


def infra_only(jobs):
    """Retry provable runner startup failure only; never failed build/test work."""
    failures=[j for j in jobs if j.get("conclusion") not in {"success","skipped","neutral"}]
    if not failures:
        return False
    for job in failures:
        if job.get("conclusion") not in INFRA:
            return False
        steps=job.get("steps") or []
        if not steps:
            if job.get("conclusion")!="startup_failure":
                return False
            continue
        if not any(s.get("name")=="Set up job" and s.get("conclusion") in INFRA for s in steps):
            return False
        # If any real work started, it is not a proven infrastructure-only failure.
        if any(s.get("name") not in SETUP and
               (s.get("status")=="in_progress" or s.get("conclusion") not in {None,"skipped"})
               for s in steps):
            return False
    return True


def check_run(api,run,expected):
    if run.get("status") in ACTIVE:
        return "pending",None
    if run.get("status")!="completed":
        return "unverified",None
    result=api.get(f'actions/runs/{run["id"]}/attempts/{run["run_attempt"]}/jobs?per_page=100')
    jobs=result.get("jobs",[])
    if result.get("total_count")!=len(jobs):
        return "unverified",None
    by_name={}
    for job in jobs:
        if job.get("name") in by_name:
            return "unverified",None
        by_name[job.get("name")]=job
    if run.get("conclusion")!="success":
        if run["run_attempt"]<MAX_RETRY_ATTEMPT and infra_only(jobs):
            return "retryable-startup",run["id"]
        return "failed",None
    # Overall green is insufficient: each required job and named test step
    # must actually succeed. Duplicated command steps must all pass.
    for name,steps in expected.items():
        job=by_name.get(name)
        if not job or job.get("status")!="completed" or job.get("conclusion")!="success":
            return "unverified",None
        for step in steps:
            matches=[s for s in job.get("steps",[]) if s.get("name")==step]
            if not matches or any(s.get("status")!="completed" or s.get("conclusion")!="success" for s in matches):
                return "unverified",None
    return "verified",None


def review_status(reviews,head):
    latest={}
    for review in sorted(reviews,key=lambda r:(r.get("submitted_at") or "",r.get("id",0))):
        user=review.get("user") or {}
        if (user.get("type")!="User" or not user.get("login") or
                review.get("author_association") not in {"OWNER","MEMBER","COLLABORATOR"}):
            continue
        if review.get("state") in {"APPROVED","CHANGES_REQUESTED","DISMISSED"}:
            latest[user["login"]]=review
    if any(v["state"]=="CHANGES_REQUESTED" for v in latest.values()):
        return "changes-requested"
    if any(v["state"]=="APPROVED" and v.get("commit_id")==head for v in latest.values()):
        return "human-approved-exact-head"
    return "human-review-required"


def plan_lane(api,number,lane):
    pr=api.get(f"pulls/{number}")
    if pr.get("merged") is True:
        return {"pr":number,"state":"merged","checks":[]}
    if not valid_pr(pr,number,lane):
        return {"pr":number,"state":"out-of-scope-or-closed","checks":[]}
    head=pr["head"]["sha"]
    response=api.get("actions/runs?"+urlencode({"head_sha":head,"event":"pull_request","per_page":100}))
    runs=response.get("workflow_runs",[])
    if response.get("total_count")!=len(runs):
        return {"pr":number,"head":head,"state":"unverified-run-list","checks":[]}
    checks=[]
    for path,expected in {**COMMON,**lane.extra}.items():
        candidates=[r for r in runs if valid_run(r,head,lane,path)]
        if not candidates:
            checks.append({"path":path,"state":"missing"}); continue
        # Never choose a green historical run while a newer one is active.
        run=max(candidates,key=lambda r:r["id"])
        state,retry=check_run(api,run,expected)
        checks.append({"path":path,"state":state,"id":run["id"],
                       "attempt":run["run_attempt"],"retry":retry})
    states={c["state"] for c in checks}
    if "failed" in states:
        status="code-or-dependency-blocked"
    elif "retryable-startup" in states:
        status="infrastructure-retry-eligible"
    elif "pending" in states:
        status="ci-pending"
    elif states!={"verified"}:
        status="evidence-incomplete"
    elif pr.get("draft") or lane.gate:
        status="draft-runtime-gate"
    else:
        reviews=api.get(f"pulls/{number}/reviews?per_page=100")
        status="review-evidence-incomplete" if len(reviews)>=100 else review_status(reviews,head)
    return {"pr":number,"head":head,"branch":lane.branch,"state":status,
            "gate":lane.gate,"checks":checks}


def reconcile(api,apply=False):
    rows=[plan_lane(api,n,lane) for n,lane in LANES.items()]
    # Discover new PRs for explicit enrollment without granting them retry rights.
    inventory=api.get("pulls?state=open&base=main&per_page=100")
    unmanaged=[{"pr":p["number"],"state":"enrollment-required"}
               for p in inventory if p.get("number") not in LANES]
    action=None
    if apply:
        for row in rows:
            if row["state"]!="infrastructure-retry-eligible":
                continue
            if any(c["state"]=="pending" for c in row["checks"]):
                continue
            check=next(c for c in row["checks"] if c.get("retry"))
            lane=LANES[row["pr"]]
            # Fresh read and re-verification of exact PR, workflow, job status
            # and attempt before the only permitted external side effect.
            pr=api.get(f'pulls/{row["pr"]}')
            run=api.get(f'actions/runs/{check["id"]}')
            if (not valid_pr(pr,row["pr"],lane) or pr["head"]["sha"]!=row["head"]
                    or not valid_run(run,row["head"],lane,check["path"])
                    or run["run_attempt"]!=check["attempt"] or run["run_attempt"]>=MAX_RETRY_ATTEMPT
                    or check_run(api,run,{**COMMON,**lane.extra}[check["path"]])[0]!="retryable-startup"):
                continue
            # No retry of a POST transport error; later hooks reconcile state.
            api.retry_failed(run["id"])
            action={"pr":row["pr"],"run":run["id"],"state":"retry-requested-not-verified"}
            break
    return {"repository":REPO,"managed":rows,"unmanaged":unmanaged,
            "inventory_complete":len(inventory)<100,"action":action}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    if args.apply and (os.environ.get("GITHUB_REF")!="refs/heads/main"
                       or os.environ.get("GITHUB_REPOSITORY")!=REPO):
        raise SystemExit("writes restricted to reviewed main in owned repository")
    report=reconcile(GitHub(os.environ["GITHUB_TOKEN"]),args.apply)
    print(json.dumps(report,indent=2))
    if summary:=os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary,"a",encoding="utf-8") as f:
            f.write("## Engineering backlog reconciliation\n\n| PR | State | CI |\n| --- | --- | --- |\n")
            for row in report["managed"]:
                items=", ".join(f'{c["path"].split("/")[-1]}: {c["state"]}' for c in row["checks"])
                f.write(f'| [#{row["pr"]}](https://github.com/{REPO}/pull/{row["pr"]}) | {row["state"]} | {items} |\n')
            f.write("\nUnmanaged PRs (explicit enrollment needed): "+json.dumps(report["unmanaged"])+"\n")
            f.write("\nRetry requested: "+json.dumps(report["action"])+"\n")
            f.write("\nNo merge, upstream write or deployment is automated.\n")

if __name__=="__main__":
    main()
