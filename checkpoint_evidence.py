"""Verify checkpoint content and main ancestry independently of dispatch."""
import json
import re
from datetime import date

def verify_checkpoint(day, revision, expected, read_at, is_ancestor):
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError("Noncanonical checkpoint date")
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        return False
    if not is_ancestor(revision):
        return False
    actual = read_at("state/" + day + ".json", revision)
    return isinstance(actual, dict) and actual == expected and actual.get("date") == day and actual.get("complete") is True
