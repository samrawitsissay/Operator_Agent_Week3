import unittest
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone

from app.policy import approvals
from app.services.session_store import initialize_session_store
from app.services.event_store import initialize_event_store
from app.tools.server import status


class TestStatusTool(unittest.TestCase):

    def setUp(self):
        self.original_db_path = approvals.DB_PATH
        self.temp_dir = tempfile.TemporaryDirectory()
        approvals.DB_PATH = Path(self.temp_dir.name) / "test.db"

        initialize_session_store()
        initialize_event_store()

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def add_event(self, event_id, minutes_old):
        timestamp = (
            datetime.now(timezone.utc)
            - timedelta(minutes=minutes_old)
        ).isoformat()

        with approvals.get_connection() as conn:
            conn.execute("""
                INSERT INTO processed_events (
                    event_id, event_type, status,
                    created_at, updated_at
                )
                VALUES (?, ?, 'processing', ?, ?)
            """, (
                event_id,
                "test",
                timestamp,
                timestamp,
            ))

    def add_session(self, run_id, session_status):
        now = datetime.now(timezone.utc).isoformat()

        with approvals.get_connection() as conn:
            conn.execute("""
                INSERT INTO operator_sessions (
                    run_id, session_id, owner_id, client_name,
                    status, request_json, response_json,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                run_id,
                f"session-{run_id}",
                "owner-001",
                "Test Client",
                session_status,
                "{}",
                "{}",
                now,
                now,
            ))

    def test_recent_processing_event_reports_working(self):
        self.add_event("event-recent", minutes_old=1)

        result = status()

        self.assertEqual(result["state"], "working")
        self.assertEqual(result["in_flight"], ["event-recent"])

    def test_stale_processing_event_does_not_report_working(self):
        self.add_event("event-stale", minutes_old=10)

        result = status()

        self.assertEqual(result["state"], "idle")
        self.assertEqual(result["in_flight"], [])

    def test_active_session_without_events_reports_idle(self):
        self.add_session("run-active", "active")

        result = status()

        self.assertEqual(result["state"], "idle")
        self.assertEqual(result["in_flight"], [])

    def test_stopped_session_reports_stopped(self):
        self.add_session("run-stopped", "stopped")

        result = status()

        self.assertEqual(result["state"], "stopped")
        self.assertEqual(result["in_flight"], [])


if __name__ == "__main__":
    unittest.main()
