import unittest

from tools.speech_evidence_protocol import (
    EvidenceRef, SpeechEvidenceActionProtocol, TranscriptLedger, TranscriptSegment,
)
from tools.voice_action_protocol import ProtocolError


class SpeechEvidenceProtocolTests(unittest.TestCase):
    def setUp(self):
        self.ledger = TranscriptLedger()
        self.protocol = SpeechEvidenceActionProtocol(self.ledger)
        self.ledger.upsert(TranscriptSegment(
            "call-1", "seg-1", 1, "Please transfer 1500 rupees to Asha",
            "speaker-1", "hi-en", 0, 2200, False))
        self.ref = self.ledger.capture("call-1", "seg-1", 16, 20, "amount", "1500")
        self.refs = [self.ref, self.ledger.capture(
            "call-1", "seg-1", 21, 27, "currency", "INR")]

    def test_action_argument_must_match_extracted_span_value(self):
        with self.assertRaisesRegex(ProtocolError, "does not match extracted evidence"):
            self.protocol.prepare(
                "transfer-mismatch", {"amount": "15000"}, [self.ref])

    def test_every_action_argument_requires_evidence_binding(self):
        with self.assertRaisesRegex(ProtocolError, "every action argument"):
            self.protocol.prepare(
                "transfer-unbound", {"amount": "1500", "currency": "INR"}, [self.ref])

    def test_provisional_transcript_cannot_be_confirmed(self):
        proposal = self.protocol.prepare(
            "transfer-1", {"amount": "1500", "currency": "INR"}, self.refs)
        with self.assertRaisesRegex(ProtocolError, "provisional"):
            self.protocol.confirm("transfer-1", proposal["digest"], 1)

    def test_final_transcript_can_be_confirmed_and_committed(self):
        self.ledger.upsert(TranscriptSegment(
            "call-1", "seg-1", 2, "Please transfer 1500 rupees to Asha",
            "speaker-1", "hi-en", 0, 2200, True))
        refs = [self.ledger.capture("call-1", "seg-1", 16, 20, "amount", "1500"),
                self.ledger.capture("call-1", "seg-1", 21, 27, "currency", "INR")]
        proposal = self.protocol.prepare(
            "transfer-1", {"amount": "1500", "currency": "INR"}, refs)
        self.protocol.confirm("transfer-1", proposal["digest"], proposal["revision"])
        receipt = self.protocol.commit("transfer-1", "idem-1")
        self.assertEqual(receipt["status"], "committed")
        self.assertEqual(receipt["evidence_digest"], proposal["evidence_digest"])

    def test_asr_revision_after_confirmation_blocks_commit(self):
        self.ledger.upsert(TranscriptSegment(
            "call-1", "seg-1", 2, "Please transfer 15000 rupees to Asha",
            "speaker-1", "hi-en", 0, 2200, True))
        refs = [self.ledger.capture("call-1", "seg-1", 16, 21, "amount", "15000"),
                self.ledger.capture("call-1", "seg-1", 22, 28, "currency", "INR")]
        proposal = self.protocol.prepare(
            "transfer-1", {"amount": "15000", "currency": "INR"}, refs)
        self.protocol.confirm("transfer-1", proposal["digest"], proposal["revision"])
        self.ledger.upsert(TranscriptSegment(
            "call-1", "seg-1", 3, "Please transfer 15000 rupees to Asha",
            "speaker-2", "hi-en", 0, 2200, True))
        with self.assertRaisesRegex(ProtocolError, "revision is stale"):
            self.protocol.commit("transfer-1", "idem-1")

    def test_speaker_reassignment_invalidates_prior_evidence(self):
        self.ledger.upsert(TranscriptSegment(
            "call-1", "seg-1", 2, "Please transfer 1500 rupees to Asha",
            "speaker-1", "hi-en", 0, 2200, True))
        refs = [self.ledger.capture("call-1", "seg-1", 16, 20, "amount", "1500"),
                self.ledger.capture("call-1", "seg-1", 21, 27, "currency", "INR")]
        proposal = self.protocol.prepare(
            "transfer-1", {"amount": "1500", "currency": "INR"}, refs)
        self.protocol.confirm("transfer-1", proposal["digest"], proposal["revision"])
        self.ledger.upsert(TranscriptSegment(
            "call-1", "seg-1", 3, "Please transfer 1500 rupees to Asha",
            "speaker-2", "hi-en", 0, 2200, True))
        with self.assertRaisesRegex(ProtocolError, "revision is stale"):
            self.protocol.commit("transfer-1", "idem-1")

    def test_same_revision_conflicting_transcript_is_rejected(self):
        with self.assertRaisesRegex(ProtocolError, "same transcript revision"):
            self.ledger.upsert(TranscriptSegment(
                "call-1", "seg-1", 1, "Please transfer 15000 rupees to Asha",
                "speaker-1", "hi-en", 0, 2200, False))

    def test_same_revision_identical_delivery_is_idempotent(self):
        original = TranscriptSegment(
            "call-1", "seg-1", 1, "Please transfer 1500 rupees to Asha",
            "speaker-1", "hi-en", 0, 2200, False)
        self.assertEqual(self.ledger.upsert(original), original)
        self.assertEqual(self.ledger.upsert(original), original)

    def test_evidence_span_must_match_exact_text(self):
        bad = EvidenceRef("call-1", "seg-1", 1, 16, 20, "15000", "amount", "1500")
        with self.assertRaisesRegex(ProtocolError, "no longer matches"):
            self.ledger.validate([bad], require_final=False)

    def test_malformed_evidence_reference_is_rejected(self):
        malformed = EvidenceRef("call-1", "seg-1", True, 16, 20, "1500", "amount", "1500")
        with self.assertRaisesRegex(ProtocolError, "fields are invalid"):
            self.ledger.validate([malformed], require_final=False)

    def test_final_revision_requires_new_action_confirmation(self):
        self.ledger.upsert(TranscriptSegment(
            "call-1", "seg-1", 2, "Please transfer 1500 rupees to Asha",
            "speaker-1", "hi-en", 0, 2200, True))
        refs = [self.ledger.capture("call-1", "seg-1", 16, 20, "amount", "1500"),
                self.ledger.capture("call-1", "seg-1", 21, 27, "currency", "INR")]
        proposal = self.protocol.prepare(
            "transfer-1", {"amount": "1500", "currency": "INR"}, refs)
        self.protocol.confirm("transfer-1", proposal["digest"], proposal["revision"])
        self.ledger.upsert(TranscriptSegment(
            "call-1", "seg-1", 3, "Please transfer 1500 rupees to Asha",
            "speaker-1", "hi-en", 0, 2250, True))
        new_refs = [self.ledger.capture("call-1", "seg-1", 16, 20, "amount", "1500"),
                    self.ledger.capture("call-1", "seg-1", 21, 27, "currency", "INR")]
        corrected = self.protocol.correct(
            "transfer-1", {"amount": "1500", "currency": "INR"}, new_refs)
        with self.assertRaisesRegex(ProtocolError, "no matching confirmation"):
            self.protocol.commit("transfer-1", "idem-2")
        self.protocol.confirm("transfer-1", corrected["digest"], corrected["revision"])
        self.assertEqual(self.protocol.commit("transfer-1", "idem-2")["status"], "committed")


if __name__ == "__main__":
    unittest.main()
