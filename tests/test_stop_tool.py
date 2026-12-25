import tempfile
import unittest
from pathlib import Path

from app.policy import approvals
from app.services import session_store
from app.tools.server import stop


class TestStopTool(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = approvals.DB_PATH
        approvals.DB_PATH = Path(self.temp_dir.name) / "stop_tool.db"

        approvals.initialize_approval_store()
        session_store.initialize_session_store()

        session_store.create_session(
            run_id="run-stop-001",
            owner_id="owner-001",
            client_name="Sim Hours",
            request_data={"goal": {"text": "Test stop"}},
        )

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_stop_ends_active_session(self):
        result = stop(
            run_id="run-stop-001",
            stop_id="stop-001",
            reason="Owner requested shutdown",
            virtual_now="2026-12-25T12:00:00Z",
        )

        self.assertTrue(result["stopped"])

        session = session_store.get_session("run-stop-001")
        self.assertEqual(session["status"], "stopped")

    def test_repeated_stop_returns_original_response(self):
        first = stop(
            run_id="run-stop-001",
            stop_id="stop-002",
            reason="Owner requested shutdown",
            virtual_now="2026-12-25T12:00:00Z",
        )

        second = stop(
            run_id="run-stop-001",
            stop_id="stop-002",
            reason="Repeated request",
            virtual_now="2026-12-25T12:01:00Z",
        )

        self.assertEqual(first, second)

    def test_invalid_virtual_time_does_not_stop_session(self):
        result = stop(
            run_id="run-stop-001",
            stop_id="stop-003",
            reason="Test invalid time",
            virtual_now="invalid-time",
        )

        self.assertFalse(result["stopped"])

        session = session_store.get_session("run-stop-001")
        self.assertEqual(session["status"], "active")

    def test_missing_reason_is_rejected(self):
        result = stop(
            run_id="run-stop-001",
            stop_id="stop-004",
            reason="",
            virtual_now="2026-12-25T12:00:00Z",
        )

        self.assertFalse(result["stopped"])

        session = session_store.get_session("run-stop-001")
        self.assertEqual(session["status"], "active")


    def test_different_run_cannot_stop_active_session(self):
        result = stop(
            run_id="run-other-002",
            stop_id="stop-other-001",
            reason="Attempt to stop another run",
            virtual_now="2026-12-25T12:00:00Z",
        )

        self.assertFalse(result["stopped"])

        session = session_store.get_session("run-stop-001")
        self.assertEqual(session["status"], "active")



if __name__ == "__main__":
    unittest.main()
