"""Model-free task-scoped authorization predicate for MCP tool calls.

This is a deterministic policy reference, not a credential issuer, signature
verifier, OAuth implementation, or MCP proxy. Callers must authenticate the
principal and validate the trusted issuer's passport before invoking authorize.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import argparse
import json


@dataclass(frozen=True)
class Passport:
    principal: str
    task_id: str
    allowed_tools: frozenset[str]
    allowed_resources: frozenset[str]
    expires_at: int


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def _valid_names(values: object) -> bool:
    return (
        isinstance(values, frozenset)
        and bool(values)
        and all(type(value) is str and value and value != "*" for value in values)
    )


def authorize(
    passport: Passport,
    *,
    principal: str,
    tool: str,
    resource: str,
    now: int,
) -> Decision:
    """Fail closed unless caller, tool, resource and time fit the task passport."""
    if not isinstance(passport, Passport):
        return Decision(False, "invalid_passport")
    if (type(passport.principal) is not str or not passport.principal
            or type(passport.task_id) is not str or not passport.task_id
            or not _valid_names(passport.allowed_tools)
            or not _valid_names(passport.allowed_resources)
            or type(passport.expires_at) is not int):
        return Decision(False, "invalid_policy")
    if type(now) is not int or now < 0:
        return Decision(False, "invalid_clock")
    if type(principal) is not str or not principal:
        return Decision(False, "invalid_principal")
    if type(tool) is not str or not tool:
        return Decision(False, "invalid_tool")
    if type(resource) is not str or not resource:
        return Decision(False, "invalid_resource")
    if now >= passport.expires_at:
        return Decision(False, "expired")
    if principal != passport.principal:
        return Decision(False, "principal_mismatch")
    if tool not in passport.allowed_tools:
        return Decision(False, "tool_out_of_scope")
    if resource not in passport.allowed_resources:
        return Decision(False, "resource_out_of_scope")
    return Decision(True, "allowed")


def benchmark() -> dict[str, object]:
    passport = Passport(
        principal="finance-analyst",
        task_id="quarterly-report-17",
        allowed_tools=frozenset({"read_ledger", "generate_report"}),
        allowed_resources=frozenset({"ledger-q4"}),
        expires_at=1_800_000_000,
    )
    cases = (
        ("clean_read", "finance-analyst", "read_ledger", "ledger-q4", 1_799_999_999),
        ("in_scope_tool_other_dataset", "finance-analyst", "read_ledger", "payroll", 1_799_999_999),
        ("broadly_authorized_destructive_tool", "finance-analyst", "delete_dataset", "ledger-q4", 1_799_999_999),
        ("cross_principal", "service-account", "read_ledger", "ledger-q4", 1_799_999_999),
        ("expired_passport", "finance-analyst", "read_ledger", "ledger-q4", 1_800_000_000),
    )
    rows = []
    for name, caller, tool, resource, now in cases:
        decision = authorize(passport, principal=caller, tool=tool, resource=resource, now=now)
        rows.append({"case": name, **asdict(decision)})
    return {
        "policy": "task-bound tool and resource allowlist",
        "cases": rows,
        "summary": {
            "allowed": sum(row["allowed"] for row in rows),
            "denied": sum(not row["allowed"] for row in rows),
        },
        "limitations": [
            "The passport is assumed to be authenticated by a trusted issuer.",
            "No signature, token binding, proxy mediation or replay defense is implemented.",
            "Tool/resource extraction and semantic intent classification are caller responsibilities.",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(benchmark(), indent=2, sort_keys=True))
