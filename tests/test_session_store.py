import unittest
import tempfile
from pathlib import Path

from app.policy import approvals
from app.services import session_store


class TestSessionStore(unittest.TestCase):

    def setUp(self):
        self.original_db_path = approvals.DB_PATH
        self.temp_dir = tempfile.TemporaryDirectory()
        approvals.DB_PATH = Path(self.temp_dir.name) / "test.db"

        session_store.initialize_session_store()

        self.request = {
            "goal": {"text": "Find qualified software customers"},
            "virtual_now": "2026-12-25T12:00:00Z",
        }

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def create(self, run_id, owner_id="owner-001"):
        return session_store.create_session(
            run_id=run_id,
            owner_id=owner_id,
            client_name="Sim Hours",
            request_data=self.request,
        )

    def test_new_session_is_accepted(self):
        response = self.create("run-001")

        self.assertTrue(response["accepted"])
        self.assertIn("session_id", response)

    def test_duplicate_run_returns_original_response(self):
        first = self.create("run-001")
        second = self.create("run-001")

        self.assertEqual(first, second)

    def test_new_run_replaces_previous_active_session(self):
        first = self.create("run-001")
        second = self.create("run-002")

        self.assertTrue(first["accepted"])
        self.assertTrue(second["accepted"])
        self.assertEqual(
            session_store.get_session("run-001")["status"],
            "stopped",
        )
        self.assertEqual(
            session_store.get_session("run-002")["status"],
            "active",
        )

    def test_different_owner_can_start_session(self):
        first = self.create("run-001", "owner-001")
        second = self.create("run-002", "owner-002")

        self.assertTrue(first["accepted"])
        self.assertTrue(second["accepted"])

    def test_stopped_session_allows_new_session(self):
        first = self.create("run-001")

        stopped = session_store.stop_session("run-001")
        second = self.create("run-002")

        self.assertTrue(first["accepted"])
        self.assertTrue(stopped)
        self.assertTrue(second["accepted"])

    def test_duplicate_replaced_run_keeps_original_response(self):
        self.create("run-001")
        first = self.create("run-002")
        self.create("run-003")
        second = self.create("run-002")

        self.assertTrue(first["accepted"])
        self.assertEqual(first, second)

    def test_session_survives_database_reinitialization(self):
        self.create("run-001")

        session_store.initialize_session_store()
        record = session_store.get_session("run-001")

        self.assertIsNotNone(record)
        self.assertEqual(record["status"], "active")

    def test_missing_run_id_is_rejected(self):
        with self.assertRaises(ValueError):
            session_store.create_session(
                "",
                "owner-001",
                "Sim Hours",
                self.request,
            )
    def test_stop_request_is_idempotent(self):
        self.create("run-001")

        first = session_store.stop_session(
            "run-001",
            stop_id="stop-001",
        )

        second = session_store.stop_session(
            "run-001",
            stop_id="stop-001",
        )

        self.assertEqual(first, second)
        self.assertTrue(first["stopped"])

    def test_unknown_run_returns_false(self):
        response = session_store.stop_session(
            "unknown-run",
            stop_id="stop-002",
        )

        self.assertFalse(response["stopped"])

    def test_stop_id_can_be_reused_for_another_run(self):
        self.create("run-001")
        self.create("run-002", owner_id="owner-002")

        first = session_store.stop_session(
            "run-001",
            stop_id="stop-003",
        )
        second = session_store.stop_session(
            "run-002",
            stop_id="stop-003",
        )

        self.assertTrue(first["stopped"])
        self.assertTrue(second["stopped"])
    def test_active_session_matches_run_id(self):
        self.create("run-001")

        session = session_store.get_active_session_for_run("run-001")

        self.assertIsNotNone(session)
        self.assertEqual(session["run_id"], "run-001")
        self.assertEqual(session["status"], "active")

    def test_different_run_id_returns_none(self):
        self.create("run-001")

        session = session_store.get_active_session_for_run("run-002")

        self.assertIsNone(session)

    def test_stopped_session_returns_none(self):
        self.create("run-001")
        session_store.stop_session("run-001")

        session = session_store.get_active_session_for_run("run-001")

        self.assertIsNone(session)

    def test_wrong_owner_returns_none(self):
        self.create("run-001", owner_id="owner-001")

        session = session_store.get_active_session_for_run(
            "run-001",
            owner_id="owner-002",
        )

        self.assertIsNone(session)
if __name__ == "__main__":
    unittest.main()
