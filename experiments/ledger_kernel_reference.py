"""Deterministic integer-minor-unit ledger reference model.

This is an executable oracle for evaluating a future verified implementation.
It is not a Rattle implementation, proof, payment processor, or persistence layer.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

MAX_MINOR_UNITS = (1 << 63) - 1


class LedgerError(ValueError):
    """A transaction violates the reference ledger contract."""


@dataclass(frozen=True)
class Posting:
    account: str
    delta: int


@dataclass(frozen=True)
class Transaction:
    transaction_id: str
    postings: tuple[Posting, ...]


@dataclass(frozen=True)
class Ledger:
    balances: tuple[tuple[str, int], ...] = ()
    applied: tuple[tuple[str, tuple[tuple[str, int], ...]], ...] = ()

    def balance(self, account: str) -> int:
        return dict(self.balances).get(account, 0)

    def apply(self, transaction: Transaction) -> "Ledger":
        """Apply atomically; identical transaction IDs are idempotent.

        Reusing an ID with a different canonical posting set is rejected.
        Amounts are signed integer minor units; positive and negative postings
        must sum to zero. This model deliberately has no overdraft policy.
        """
        txid = transaction.transaction_id
        if not isinstance(txid, str) or not txid.strip():
            raise LedgerError("transaction_id must be a non-empty string")
        if not isinstance(transaction.postings, tuple) or len(transaction.postings) < 2:
            raise LedgerError("at least two postings are required")

        canonical: dict[str, int] = {}
        for posting in transaction.postings:
            if not isinstance(posting.account, str) or not posting.account.strip():
                raise LedgerError("account must be a non-empty string")
            if isinstance(posting.delta, bool) or not isinstance(posting.delta, int):
                raise LedgerError("posting delta must be an integer minor-unit amount")
            if posting.delta == 0:
                raise LedgerError("zero-value postings are not allowed")
            if abs(posting.delta) > MAX_MINOR_UNITS:
                raise LedgerError("posting exceeds signed 64-bit magnitude")
            if posting.account in canonical:
                raise LedgerError("duplicate account within transaction")
            canonical[posting.account] = posting.delta

        if sum(canonical.values()) != 0:
            raise LedgerError("transaction postings must conserve value")
        fingerprint = tuple(sorted(canonical.items()))
        prior = dict(self.applied).get(txid)
        if prior is not None:
            if prior != fingerprint:
                raise LedgerError("transaction_id reused with different postings")
            return self

        updated = dict(self.balances)
        for account, delta in canonical.items():
            value = updated.get(account, 0) + delta
            if abs(value) > MAX_MINOR_UNITS:
                raise LedgerError("resulting balance exceeds signed 64-bit range")
            updated[account] = value

        # Construct the new immutable state only after every validation succeeds.
        return Ledger(
            balances=tuple(sorted((k, v) for k, v in updated.items() if v != 0)),
            applied=tuple(sorted((*self.applied, (txid, fingerprint)))),
        )


def apply_all(ledger: Ledger, transactions: Iterable[Transaction]) -> Ledger:
    """Apply a sequence, returning a new state or raising without mutating input."""
    current = ledger
    for transaction in transactions:
        current = current.apply(transaction)
    return current
