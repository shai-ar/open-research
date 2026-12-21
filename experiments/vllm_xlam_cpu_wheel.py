"""Resolve one exact-revision official CPU wheel; never fall back to PyPI vLLM."""
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, unquote
from urllib.request import urlopen, Request
from pathlib import PurePosixPath
import sys

REV="61fffbc9c81d802c8c0b61cc647f5291e6f59f5f"
INDEX=f"https://wheels.vllm.ai/{REV}/cpu/vllm/"

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            href=dict(attrs).get("href")
            if href:
                self.links.append(href)

def select(html):
    parser=Links()
    parser.feed(html)
    candidates=set()
    for href in parser.links:
        url=urljoin(INDEX,href)
        parts=urlsplit(url)
        filename=unquote(PurePosixPath(parts.path).name)
        if (parts.scheme=="https" and parts.hostname=="wheels.vllm.ai"
            and REV in parts.path and filename.startswith("vllm-")
            and "cpu" in filename and "x86_64" in filename and filename.endswith(".whl")
            and REV[:8] in filename):
            candidates.add(url)
    if len(candidates)!=1:
        raise RuntimeError(f"expected exactly one pinned x86 CPU wheel, got {len(candidates)}")
    return candidates.pop()

if __name__=="__main__":
    with urlopen(Request(INDEX, headers={"User-Agent":"open-research-native-cpu/1.0"}),
                 timeout=30) as response:
        payload=response.read(2_000_001)
    if len(payload)>2_000_000:
        raise RuntimeError("CPU wheel index too large")
    wheel=select(payload.decode("utf-8"))
    print(f"Resolved official CPU wheel for {REV}: {wheel}",file=sys.stderr)
    print(wheel)
