import json
import unittest
from pathlib import Path

from triage import process


class TriageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(Path("client-inbox.json").read_text(encoding="utf-8"))
        cls.results = {r["message_id"]: r for r in process(cls.data)}

    def test_only_exact_ticket_matches_are_used_and_duplicates_are_flagged(self):
        self.assertEqual(self.results["m05"]["ticket_id"], "SR-40087")
        self.assertEqual(self.results["m14"]["ticket_id"], None)  # SR-4011 is incomplete
        for message_id in ("m01", "m07", "m15"):
            self.assertTrue(self.results[message_id]["duplicate_thread"])

    def test_sensitive_and_safety_messages_are_never_sendable(self):
        self.assertEqual(self.results["m08"]["category"], "sensitive_data")
        self.assertEqual(self.results["m11"]["category"], "safety")
        for message_id in ("m08", "m11"):
            self.assertEqual(self.results[message_id]["send_status"], "human_review_required")
        self.assertNotIn("4521 8890 1234", self.results["m08"]["reply_draft"])


if __name__ == "__main__":
    unittest.main()
