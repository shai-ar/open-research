"""Conservative rolling delivery counts from evidence-reviewed JSON Lines.

The report validates evidence identifiers and deduplicates scopes; it does not
contact GitHub or certify that a supplied CI run actually passed. Review each
entry against the remote exact SHA and actual job steps before adding it.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re


TARGET = 63
SHA = re.compile(r"[0-9a-f]{40}\Z")
REPOSITORY = "shai-ar/open-research"


def timestamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("timezone-aware timestamp required")
    return dt.astimezone(timezone.utc)


def load_entries(path):
    with Path(path).open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def summarize(entries, as_of, target=TARGET):
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("timezone-aware as_of required")
    if type(target) is not int or target < 1:
        raise ValueError("positive target required")
    end = as_of.astimezone(timezone.utc)
    start = end - timedelta(hours=24)
    grouped = {}
    references = {}
    for entry in entries:
        scope = entry["scope"]
        pr = entry["pr"]
        repo = entry["repo"]
        sha = entry["verified_sha"]
        runs = entry["ci_runs"]
        outcome = entry["outcome"]
        status = entry["status"]
        if (repo != REPOSITORY or not isinstance(scope, str) or not scope.strip()
                or type(pr) is not int or pr < 1 or not isinstance(sha, str) or not SHA.fullmatch(sha)
                or status not in {"merged", "draft", "review-ready"}
                or not isinstance(outcome, str) or not outcome.strip()
                or not isinstance(runs, list) or not runs
                or any(type(run) is not int or run < 1 for run in runs)):
            raise ValueError(f"invalid evidence for scope: {scope!r}")
        # A PR and its commits represent one scope; a different key cannot
        # convert the same evidence into a second count.
        for identity in ((repo, "pr", pr), (repo, "sha", sha)):
            if identity in references and references[identity] != scope:
                raise ValueError(f"evidence reused by multiple scopes: {identity!r}")
            references[identity] = scope

        delivered = timestamp(entry["delivered_at"])
        verified = timestamp(entry["verified_at"])
        # Future evidence cannot affect this as-of snapshot.
        if delivered > end or verified > end:
            continue

        group = grouped.setdefault(
            scope,
            {"first_delivered": delivered, "latest_verified": None, "entry": None},
        )
        # Delivery age is immutable across retries and later verification.
        if delivered < group["first_delivered"]:
            group["first_delivered"] = delivered

        current = group["latest_verified"]
        if current is None or verified > current:
            group["latest_verified"] = verified
            group["entry"] = entry
        elif verified == current and entry != group["entry"]:
            raise ValueError(f"conflicting evidence verification timestamp for scope: {scope!r}")

    rows = [
        group["entry"]
        for group in grouped.values()
        if start < group["first_delivered"] <= end and group["entry"] is not None
    ]
    rows.sort(key=lambda entry: entry["scope"])
    count = len(rows)
    return {
        "window_start_exclusive": start.isoformat(),
        "window_end_inclusive": end.isoformat(),
        "target": target,
        "verified_scopes": count,
        "shortfall": max(target - count, 0),
        "merged": sum(e["status"] == "merged" for e in rows),
        "draft_or_review_ready": sum(e["status"] != "merged" for e in rows),
        "scope_ids": [e["scope"] for e in rows],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", default="docs/contribution-delivery.jsonl")
    parser.add_argument("--as-of", help="ISO timestamp; defaults to current UTC")
    args = parser.parse_args()
    as_of = timestamp(args.as_of) if args.as_of else datetime.now(timezone.utc)
    print(json.dumps(summarize(load_entries(args.ledger), as_of), indent=2))


if __name__ == "__main__":
    main()
