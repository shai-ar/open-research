import unittest

from tools.voice_action_protocol import ActionProtocol, ProtocolError


class ActionProtocolTests(unittest.TestCase):
    def setUp(self):
        self.protocol = ActionProtocol()
        self.proposal = self.protocol.prepare(
            "payment-1", {"recipient": "Asha", "amount": "1500", "currency": "INR"})

    def test_confirmed_unchanged_action_commits(self):
        self.protocol.confirm("payment-1", self.proposal["digest"], 1)
        receipt = self.protocol.commit("payment-1", "idem-1")
        self.assertEqual(receipt["status"], "committed")
        self.assertEqual(receipt["revision"], 1)

    def test_correction_invalidates_old_confirmation(self):
        self.protocol.confirm("payment-1", self.proposal["digest"], 1)
        corrected = self.protocol.correct(
            "payment-1", {"recipient": "Asha", "amount": "15000", "currency": "INR"})
        self.assertEqual(corrected["revision"], 2)
        with self.assertRaisesRegex(ProtocolError, "no matching confirmation"):
            self.protocol.commit("payment-1", "idem-1")
        with self.assertRaisesRegex(ProtocolError, "does not match"):
            self.protocol.confirm("payment-1", self.proposal["digest"], 1)

    def test_corrected_payload_requires_new_confirmation(self):
        self.protocol.confirm("payment-1", self.proposal["digest"], 1)
        corrected = self.protocol.correct(
            "payment-1", {"recipient": "Asha", "amount": "15000", "currency": "INR"})
        self.protocol.confirm("payment-1", corrected["digest"], 2)
        receipt = self.protocol.commit("payment-1", "idem-2")
        self.assertEqual(receipt["digest"], corrected["digest"])
        self.assertEqual(receipt["revision"], 2)

    def test_duplicate_commit_returns_identical_receipt(self):
        self.protocol.confirm("payment-1", self.proposal["digest"], 1)
        first = self.protocol.commit("payment-1", "idem-1")
        second = self.protocol.commit("payment-1", "idem-1")
        self.assertEqual(first, second)
        self.assertEqual(len([r for r in self.protocol.receipts("payment-1")
                              if r["event"] == "committed"]), 1)

    def test_idempotency_key_conflict_fails_closed(self):
        self.protocol.confirm("payment-1", self.proposal["digest"], 1)
        self.protocol.commit("payment-1", "idem-1")
        other = self.protocol.prepare("payment-2", {"recipient": "Mira", "amount": "7"})
        self.protocol.confirm("payment-2", other["digest"], 1)
        with self.assertRaisesRegex(ProtocolError, "reused"):
            self.protocol.commit("payment-2", "idem-1")

    def test_old_key_cannot_replay_after_payload_reverts_at_new_revision(self):
        self.protocol.confirm("payment-1", self.proposal["digest"], 1)
        first = self.protocol.commit("payment-1", "idem-1")
        self.assertEqual(first["revision"], 1)

        # A new action represents a later intent revision; this also models a
        # durable implementation where a completed action can be amended.
        later = ActionProtocol()
        original = later.prepare(
            "payment-2", {"recipient": "Asha", "amount": "1500", "currency": "INR"})
        changed = later.correct(
            "payment-2", {"recipient": "Asha", "amount": "15000", "currency": "INR"})
        reverted = later.correct(
            "payment-2", {"recipient": "Asha", "amount": "1500", "currency": "INR"})
        self.assertEqual(reverted["digest"], original["digest"])
        self.assertEqual(reverted["revision"], 3)
        later.confirm("payment-2", reverted["digest"], 3)
        # Reusing a prior revision's key must not replay its receipt.
        later.idempotency["idem-old"] = (
            "payment-2", original["digest"], 1,
            {"action_id": "payment-2", "revision": 1, "digest": original["digest"]})
        with self.assertRaisesRegex(ProtocolError, "revision"):
            later.commit("payment-2", "idem-old")

    def test_second_key_cannot_commit_same_action_twice(self):
        self.protocol.confirm("payment-1", self.proposal["digest"], 1)
        self.protocol.commit("payment-1", "idem-1")
        with self.assertRaisesRegex(ProtocolError, "already committed"):
            self.protocol.commit("payment-1", "idem-2")

    def test_cancel_prevents_commit(self):
        self.protocol.confirm("payment-1", self.proposal["digest"], 1)
        self.protocol.cancel("payment-1")
        with self.assertRaisesRegex(ProtocolError, "cancelled"):
            self.protocol.commit("payment-1", "idem-1")

    def test_missing_confirmation_fails_closed(self):
        with self.assertRaisesRegex(ProtocolError, "no matching confirmation"):
            self.protocol.commit("payment-1", "idem-1")

    def test_same_payload_correction_does_not_invalidate_confirmation(self):
        self.protocol.confirm("payment-1", self.proposal["digest"], 1)
        result = self.protocol.correct(
            "payment-1", {"currency": "INR", "amount": "1500", "recipient": "Asha"})
        self.assertTrue(result["unchanged"])
        self.protocol.commit("payment-1", "idem-1")

    def test_payload_must_be_finite_json_object(self):
        with self.assertRaisesRegex(ProtocolError, "non-empty object"):
            self.protocol.prepare("empty", {})
        with self.assertRaisesRegex(ProtocolError, "canonical JSON"):
            self.protocol.prepare("nan", {"amount": float("nan")})

    def test_receipt_trace_is_deterministic(self):
        def run():
            p = ActionProtocol()
            proposal = p.prepare("a", {"amount": "10", "currency": "EUR"})
            p.confirm("a", proposal["digest"], 1)
            return p.commit("a", "key"), p.receipts("a")
        self.assertEqual(run(), run())

    def test_naive_action_id_only_confirmation_accepts_stale_payload(self):
        # Deliberately unsafe negative control: action identity alone is insufficient.
        confirmed_action_ids = {"payment-1"}
        original = {"recipient": "Asha", "amount": "1500"}
        corrected = {"recipient": "Asha", "amount": "15000"}
        naive_commit_allowed = "payment-1" in confirmed_action_ids
        self.assertTrue(naive_commit_allowed)
        self.assertNotEqual(original, corrected)


if __name__ == "__main__":
    unittest.main()
