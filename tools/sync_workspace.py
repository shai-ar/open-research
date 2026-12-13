"""Read-only workspace synchronization; never pushes or overwrites local work."""
import argparse
import json
import subprocess
from pathlib import Path

PROJECTS = ["engineering-portfolio","engineering-intelligence-lab","ai-engineering-research-lab","appsec-engineering-lab","devsecops-platform","api-security-engineering","llm-security-platform","vulnerability-management","secure-travel-architecture"]
def git(*args):
    return subprocess.check_output(["git", *args], text=True, timeout=180).strip()

def sync(root):
    root.mkdir(parents=True, exist_ok=True)
    results = {}
    for name in PROJECTS:
        url = "https://github.com/shai-ar/" + name + ".git"
        dest = root / name
        try:
            if not dest.exists():
                git("clone", "--", url, str(dest))
            if git("-C", str(dest), "remote", "get-url", "origin") != url:
                raise ValueError("unexpected origin")
            if git("-C", str(dest), "status", "--porcelain"):
                raise ValueError("local changes; refusing update")
            git("-C", str(dest), "fetch", "origin")
            git("-C", str(dest), "merge", "--ff-only", "@{upstream}")
            results[name] = {"commit": git("-C", str(dest), "rev-parse", "HEAD")}
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            results[name] = {"error": type(exc).__name__}
    return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    result = sync(args.workspace)
    print(json.dumps(result, indent=2))
    raise SystemExit(any("error" in value for value in result.values()))
