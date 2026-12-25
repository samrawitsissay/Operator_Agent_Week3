import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.policy import approvals
from app.services import event_store, session_store
from app.services.delivery import deliver_event


class TestDelivery(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = approvals.DB_PATH
        approvals.DB_PATH = Path(self.temp_dir.name) / "delivery.db"

        approvals.initialize_approval_store()
        session_store.initialize_session_store()
        event_store.initialize_event_store()

        session_store.create_session(
            run_id="run-001",
            owner_id="owner-001",
            client_name="Sim Hours",
            request_data={"goal": {"text": "Test delivery"}},
        )

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()
    def deliver(self, event_id, kind="mail.received", payload=None, run_id="run-001"):
        return deliver_event(
            run_id=run_id,
            event_id=event_id,
            kind=kind,
            virtual_now="2026-12-25T12:00:00Z",
            payload=payload or {
                "run_id": "run-001",
                "prospect_id": "prospect-001",
                "message": "I am interested in a demo.",
            },
        )    

    def test_different_run_cannot_process_event(self):
        result = self.deliver(
            "event-010",
            run_id="run-002",
        )

        self.assertEqual(result["status"], "deferred")
        self.assertIn("No active operator session", result["summary"])

    def test_missing_run_id_is_rejected(self):
        result = deliver_event(
            run_id="",
            event_id="event-011",
            kind="mail.received",
            virtual_now="2026-12-25T12:00:00Z",
            payload={
                "run_id": "run-001",
                "prospect_id": "prospect-001",
                "message": "Hello",
            },
        )

        self.assertEqual(result["status"], "ignored")
        self.assertIn("Run ID is required", result["summary"])

    def test_mail_received_is_handled(self):
        result = self.deliver("event-001")

        self.assertEqual(result["status"], "handled")
        self.assertIn("positive_interest", result["summary"])

    def test_duplicate_completed_event_returns_original_response(self):
        first = self.deliver("event-002")
        second = self.deliver("event-002")

        self.assertEqual(first, second)

    def test_reused_event_id_with_different_payload_is_rejected(self):
        self.deliver("event-003")

        second = self.deliver(
            "event-003",
            payload={
                "run_id": "run-001",
                "prospect_id": "prospect-001",
                "message": "Please unsubscribe.",
            },
        )

        self.assertEqual(second["status"], "ignored")
        self.assertIn("different event data", second["summary"])

    def test_missing_message_is_deferred(self):
        result = self.deliver(
            "event-004",
            payload={"run_id": "run-001", "prospect_id": "prospect-001"},
        )

        self.assertEqual(result["status"], "deferred")

    def test_stopped_session_cannot_receive_events(self):
        session_store.stop_session("run-001")

        result = self.deliver("event-005")

        self.assertEqual(result["status"], "deferred")

    def test_approval_decision_is_deferred(self):
        result = self.deliver(
            "event-006",
            kind="approval.decided",
            payload={"run_id": "run-001", "approval_id": "approval-001"},
        )

        self.assertEqual(result["status"], "deferred")

    def test_owner_change_is_deferred(self):
        result = self.deliver(
            "event-007",
            kind="owner.changed",
            payload={"run_id": "run-001"},
        )

        self.assertEqual(result["status"], "deferred")

    def test_tick_uses_virtual_time(self):
        with patch(
            "app.services.delivery.run_heartbeat",
            return_value={"processed_count": 0, "results": []},
        ) as heartbeat:
            result = self.deliver(
                "event-008",
                kind="tick",
                payload={"run_id": "run-001"},
            )

        heartbeat.assert_called_once_with(
            limit=10,
            now="2026-12-25T12:00:00Z",
            require_active_session=True,
        )
        self.assertEqual(result["status"], "handled")

    def test_unknown_event_is_ignored(self):
        result = self.deliver(
            "event-009",
            kind="unknown.event",
            payload={"run_id": "run-001"},
        )

        self.assertEqual(result["status"], "ignored")
if __name__ == "__main__":
    unittest.main()
