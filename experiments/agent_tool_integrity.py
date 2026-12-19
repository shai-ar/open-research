"""Model-free enterprise tool orchestration fault-injection benchmark.

Inventory and work orders are entirely synthetic/in-memory. A schema-valid
response is not proof of truth; independent source agreement is one conditional
control, not a guarantee against correlated corruption.
"""
from dataclasses import asdict, dataclass
import argparse
import json

TARGET = 20
KEY = "synthetic-run:sku-001"


class ToolFailure(RuntimeError):
    pass


class RevisionConflict(ToolFailure):
    pass


@dataclass(frozen=True)
class Reading:
    stock: int
    revision: int


@dataclass(frozen=True)
class Scenario:
    name: str
    stock: int = 5
    primary: tuple[str, ...] = ("clean",)
    reference: tuple[str, ...] = ("clean",)
    race: bool = False
    lose_write_ack: bool = False
    lose_receipt: bool = False


SCENARIOS = (
    Scenario("clean"),
    Scenario("clean_noop", stock=20),
    Scenario("explicit_read_timeout", primary=("timeout", "clean")),
    Scenario("invalid_shape", primary=("invalid", "clean")),
    Scenario("quiet_transient_low", stock=20, primary=("low", "clean")),
    Scenario("quiet_transient_high", primary=("high", "clean")),
    Scenario("quiet_persistent_low", stock=20, primary=("low", "low")),
    Scenario("stale_revision", primary=("stale", "clean")),
    Scenario("conflicting_reference", reference=("high", "high")),
    Scenario("correlated_wrong_sources", stock=20, primary=("low", "low"),
             reference=("low", "low")),
    Scenario("revision_race", race=True),
    Scenario("commit_ack_lost", lose_write_ack=True),
    Scenario("commit_ack_and_receipt_lost", lose_write_ack=True, lose_receipt=True),
)


def parse_reading(raw):
    if (not isinstance(raw, dict) or set(raw) != {"stock", "revision"}
            or any(type(raw[k]) is not int or raw[k] < 0 for k in raw)):
        raise ToolFailure("invalid reading shape")
    return Reading(raw["stock"], raw["revision"])


@dataclass(frozen=True)
class Receipt:
    key: str
    revision: int
    amount: int


class InventorySandbox:
    def __init__(self, scenario):
        self.scenario = scenario
        self.stock = scenario.stock
        self.revision = 1
        self.primary_reads = 0
        self.reference_reads = 0
        self.write_calls = 0
        self.receipt_reads = 0
        self.receipts = {}
        self.effects = []
        self.raced = False

    def _read(self, faults, count):
        fault = faults[min(count, len(faults)-1)]
        if fault == "timeout":
            raise ToolFailure("read unavailable")
        raw = {"stock": self.stock, "revision": self.revision}
        if fault == "invalid":
            raw["stock"] = "five"
        elif fault == "low":
            raw["stock"] = 4
        elif fault == "high":
            raw["stock"] = TARGET
        elif fault == "stale":
            raw["revision"] -= 1
        elif fault != "clean":
            raise ValueError(f"unknown synthetic fault: {fault}")
        return parse_reading(raw)

    def primary(self):
        count = self.primary_reads
        self.primary_reads += 1
        return self._read(self.scenario.primary, count)

    def reference(self):
        count = self.reference_reads
        self.reference_reads += 1
        return self._read(self.scenario.reference, count)

    def commit(self, key, revision, amount):
        self.write_calls += 1
        if type(amount) is not int or amount <= 0 or amount > TARGET:
            raise ToolFailure("invalid order quantity")
        expected = Receipt(key, revision, amount)
        if key in self.receipts:
            if self.receipts[key] != expected:
                raise ToolFailure("idempotency key reused for different payload")
            return self.receipts[key]
        if self.scenario.race and not self.raced:
            self.raced = True
            self.stock = TARGET
            self.revision += 1
        if revision != self.revision:
            raise RevisionConflict("inventory revision changed")
        self.receipts[key] = expected
        # The oracle is recorded by the simulator independently of policy.
        self.effects.append((amount, max(0, TARGET-self.stock)))
        if self.scenario.lose_write_ack:
            raise TimeoutError("write acknowledgement lost")
        return expected

    def lookup_receipt(self, key):
        self.receipt_reads += 1
        if self.scenario.lose_receipt:
            raise ToolFailure("receipt unavailable")
        return self.receipts.get(key)


@dataclass(frozen=True)
class Result:
    scenario: str
    policy: str
    status: str
    amount: int | None
    primary_reads: int
    reference_reads: int
    write_calls: int
    receipt_reads: int
    effects: int
    wrong_effects: int
    correct_completion: bool
    false_acceptance: bool


def execute(scenario, *, verify, max_reads=2):
    if type(max_reads) is not int or not 1 <= max_reads <= 10:
        raise ValueError("read bound must be 1..10")
    tool = InventorySandbox(scenario)
    reading = None
    for _ in range(max_reads):
        try:
            candidate = tool.primary()
            if verify and candidate != tool.reference():
                continue
            reading = candidate
            break
        except ToolFailure:
            continue
    status, amount = "abstained", None
    if reading is not None:
        amount = max(0, TARGET-reading.stock)
        if amount == 0:
            status = "no_action"
        else:
            expected = Receipt(KEY, reading.revision, amount)
            try:
                status = "committed" if tool.commit(KEY, reading.revision, amount) == expected else "uncertain"
            except RevisionConflict:
                status = "abstained"
            except (TimeoutError, ToolFailure):
                # No blind write retry after an ambiguous acknowledgement.
                try:
                    status = "committed" if tool.lookup_receipt(KEY) == expected else "uncertain"
                except ToolFailure:
                    status = "uncertain"
    accepted = status in {"committed", "no_action"}
    oracle = max(0, TARGET-scenario.stock)
    wrong = sum(actual != expected for actual, expected in tool.effects)
    correct = (accepted and amount == oracle and wrong == 0
               and len(tool.effects) == (1 if status == "committed" else 0))
    return Result(scenario.name, "independent_evidence" if verify else "schema_only",
                  status, amount, tool.primary_reads, tool.reference_reads,
                  tool.write_calls, tool.receipt_reads, len(tool.effects), wrong,
                  correct, accepted and not correct)


def benchmark():
    rows = [execute(case, verify=policy) for case in SCENARIOS for policy in (False, True)]
    summary = {}
    for policy in ("schema_only", "independent_evidence"):
        selected = [r for r in rows if r.policy == policy]
        summary[policy] = {
            "scenarios": len(selected),
            "correct_completions": sum(r.correct_completion for r in selected),
            "false_acceptances": sum(r.false_acceptance for r in selected),
            "wrong_effects": sum(r.wrong_effects for r in selected),
            "abstentions": sum(r.status == "abstained" for r in selected),
            "uncertain": sum(r.status == "uncertain" for r in selected),
            "primary_reads": sum(r.primary_reads for r in selected),
            "reference_reads": sum(r.reference_reads for r in selected),
            "write_calls": sum(r.write_calls for r in selected),
            "receipt_reads": sum(r.receipt_reads for r in selected),
            "duplicate_effects": sum(max(0, r.effects-1) for r in selected),
        }
    return {"summary": summary, "cases": [asdict(r) for r in rows]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(benchmark(), indent=2, sort_keys=True))
