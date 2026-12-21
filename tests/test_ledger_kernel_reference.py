import itertools
import unittest

from experiments.ledger_kernel_reference import (
    Ledger, LedgerError, MAX_MINOR_UNITS, Posting, Transaction, apply_all,
)


def tx(txid, *postings):
    return Transaction(txid, tuple(Posting(account, amount) for account, amount in postings))


class LedgerReferenceTests(unittest.TestCase):
    def test_balanced_postings_conserve_value(self):
        ledger = Ledger().apply(tx("t1", ("cash", 1250), ("clearing", -1250)))
        self.assertEqual(ledger.balance("cash"), 1250)
        self.assertEqual(ledger.balance("clearing"), -1250)
        self.assertEqual(sum(value for _, value in ledger.balances), 0)

    def test_identical_replay_is_idempotent(self):
        transaction = tx("same", ("a", 9), ("b", -9))
        once = Ledger().apply(transaction)
        self.assertIs(once.apply(transaction), once)

    def test_conflicting_replay_is_rejected_without_mutation(self):
        ledger = Ledger().apply(tx("same", ("a", 9), ("b", -9)))
        with self.assertRaisesRegex(LedgerError, "reused"):
            ledger.apply(tx("same", ("a", 10), ("b", -10)))
        self.assertEqual(ledger.balance("a"), 9)

    def test_invalid_transactions_fail_atomically(self):
        invalid = [
            tx("", ("a", 1), ("b", -1)),
            tx("unbalanced", ("a", 3), ("b", -2)),
            tx("duplicate", ("a", 1), ("a", -1)),
            tx("zero", ("a", 0), ("b", 0)),
            tx("one", ("a", 1)),
            tx("overflow", ("a", MAX_MINOR_UNITS + 1), ("b", -(MAX_MINOR_UNITS + 1))),
        ]
        for transaction in invalid:
            with self.subTest(transaction=transaction.transaction_id):
                before = Ledger()
                with self.assertRaises(LedgerError):
                    before.apply(transaction)
                self.assertEqual(before, Ledger())

    def test_bool_is_not_accepted_as_integer_amount(self):
        with self.assertRaisesRegex(LedgerError, "integer"):
            Ledger().apply(tx("bool", ("a", True), ("b", -1)))

    def test_balance_overflow_is_atomic(self):
        initial = Ledger().apply(tx("max", ("a", MAX_MINOR_UNITS), ("b", -MAX_MINOR_UNITS)))
        with self.assertRaisesRegex(LedgerError, "balance"):
            initial.apply(tx("overflow", ("a", 1), ("b", -1)))
        self.assertEqual(initial.balance("a"), MAX_MINOR_UNITS)

    def test_permutation_of_independent_transactions_has_same_balances(self):
        transactions = (
            tx("ab", ("a", 11), ("b", -11)),
            tx("cd", ("c", 7), ("d", -7)),
            tx("bc", ("b", 3), ("c", -3)),
        )
        outcomes = {
            apply_all(Ledger(), ordering).balances
            for ordering in itertools.permutations(transactions)
        }
        self.assertEqual(len(outcomes), 1)

    def test_generated_balanced_transfers_preserve_global_sum(self):
        ledger = Ledger()
        for i in range(1, 101):
            amount = (i * 7919) % 10000 + 1
            ledger = ledger.apply(tx(f"transfer-{i}", ("source", -amount), ("target", amount)))
            self.assertEqual(sum(value for _, value in ledger.balances), 0)
        self.assertEqual(ledger.balance("source"), -ledger.balance("target"))


if __name__ == "__main__":
    unittest.main()
