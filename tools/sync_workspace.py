"""Synchronize exact locked source revisions without pushing or resetting local work."""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path

def git(*args):
    return subprocess.check_output(["git","-c","core.hooksPath=/dev/null",*args],text=True,timeout=180,env={**os.environ,"GIT_TERMINAL_PROMPT":"0"}).strip()

def sync(root, lock):
    root.mkdir(parents=True,exist_ok=True)
    results={}
    for name, sha in lock.items():
        try:
            if not re.fullmatch(r"[a-z0-9-]+",name) or not re.fullmatch(r"[a-f0-9]{40}",sha):
                raise ValueError("invalid lock entry")
            url="https://github.com/shai-ar/"+name+".git"
            dest=root/name
            if dest.is_symlink():
                raise ValueError("symlink destination")
            if not dest.exists():
                git("clone","--no-checkout","--",url,str(dest))
                git("-C",str(dest),"checkout","--detach",sha)
            else:
                def local(*args):
                    return git("-C",str(dest),*args)
                if Path(local("rev-parse","--show-toplevel")).resolve()!=dest.resolve():
                    raise ValueError("not a standalone checkout")
                if local("remote","get-url","origin")!=url:
                    raise ValueError("unexpected origin")
                if local("status","--porcelain"):
                    raise ValueError("dirty checkout")
                if local("rev-parse","HEAD")!=sha:
                    raise ValueError("different revision; use a fresh workspace")
            if git("-C",str(dest),"rev-parse","HEAD")!=sha:
                raise ValueError("revision mismatch")
            results[name]={"commit":sha}
        except (ValueError,OSError,subprocess.SubprocessError) as exc:
            results[name]={"error":type(exc).__name__}
    return results

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace",type=Path)
    parser.add_argument("--lock",type=Path,default=Path(__file__).resolve().parents[1]/"workspace.lock.json")
    args=parser.parse_args()
    result=sync(args.workspace,json.loads(args.lock.read_text()))
    print(json.dumps(result,indent=2))
    raise SystemExit(any("error" in value for value in result.values()))
