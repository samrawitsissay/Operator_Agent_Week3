import unittest
import tempfile
from pathlib import Path

from app.policy import approvals
from app.services import session_store


class TestWorldTokenStorage(unittest.TestCase):

    def setUp(self):
        self.original_db_path = approvals.DB_PATH
        self.temp_dir = tempfile.TemporaryDirectory()
        approvals.DB_PATH = Path(self.temp_dir.name) / "test.db"

        session_store.initialize_session_store()

        session_store.create_session(
            run_id="run-token-test",
            owner_id="owner-001",
            client_name="Test Client",
            request_data={"goal": {"text": "Test"}},
        )

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_token_is_encrypted_in_database(self):
        token = "fake-world-token-123"

        session_store.store_world_token("run-token-test", token)

        with approvals.get_connection() as conn:
            record = conn.execute("""
                SELECT world_token_encrypted
                FROM operator_sessions
                WHERE run_id = ?
            """, ("run-token-test",)).fetchone()

        self.assertIsNotNone(record["world_token_encrypted"])
        self.assertNotEqual(
            record["world_token_encrypted"],
            token,
        )

    def test_token_can_be_retrieved(self):
        token = "fake-world-token-456"

        session_store.store_world_token("run-token-test", token)

        retrieved = session_store.get_world_token("run-token-test")

        self.assertEqual(retrieved, token)

    def test_missing_token_returns_none(self):
        result = session_store.get_world_token("run-token-test")

        self.assertIsNone(result)

    def test_token_cannot_be_stored_for_unknown_session(self):
        with self.assertRaises(ValueError):
            session_store.store_world_token(
                "unknown-run",
                "fake-token",
            )


if __name__ == "__main__":
    unittest.main()
