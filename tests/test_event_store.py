
import unittest
import uuid

from app.services.event_store import (
    initialize_event_store,
    claim_event,
    complete_event,
    fail_event,
    get_event_status,
)


class TestEventStore(unittest.TestCase):

    def setUp(self):
        initialize_event_store()
        self.event_id = f"test-{uuid.uuid4()}"

    def test_new_event_can_be_claimed(self):
        result = claim_event(self.event_id, "research")
        self.assertTrue(result)

    def test_duplicate_event_is_rejected(self):
        first = claim_event(self.event_id, "research")
        second = claim_event(self.event_id, "research")
        self.assertTrue(first)
        self.assertFalse(second)

    def test_claimed_event_can_be_completed(self):
        claim_event(self.event_id, "research")
        result = complete_event(self.event_id)
        status = get_event_status(self.event_id)
        self.assertTrue(result)
        self.assertEqual(status["status"], "completed")

    def test_failed_event_records_error(self):
        claim_event(self.event_id, "research")
        result = fail_event(self.event_id, "Test failure")
        status = get_event_status(self.event_id)
        self.assertTrue(result)
        self.assertEqual(status["status"], "failed")
        self.assertEqual(status["error"], "Test failure")
    def test_completed_event_stores_original_response(self):
        claim_event(self.event_id, "mail.received")

        original_response = {
            "event_id": self.event_id,
            "status": "handled",
            "summary": "Email processed successfully.",
        }

        complete_event(self.event_id, original_response)

        status = get_event_status(self.event_id)

        self.assertEqual(status["status"], "completed")
        self.assertEqual(status["response"], original_response)

    def test_duplicate_completed_event_preserves_original_response(self):
        claim_event(self.event_id, "mail.received")

        original_response = {
            "event_id": self.event_id,
            "status": "handled",
        }

        complete_event(self.event_id, original_response)

        duplicate_claim = claim_event(self.event_id, "mail.received")
        status = get_event_status(self.event_id)

        self.assertFalse(duplicate_claim)
        self.assertEqual(status["response"], original_response)

if __name__ == "__main__":
    unittest.main()
