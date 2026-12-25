import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.policy import approvals
from app.services import session_store
from app.tools.server import start_session


class TestStartSession(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = approvals.DB_PATH
        approvals.DB_PATH = Path(self.temp_dir.name) / "test.db"
        session_store.initialize_session_store()

        self.payload = {
            "run_id": "test-run-001",
            "client_name": "Test Client",
            "brief": "Test operator brief",
            "goal": {
                "text": "Complete the test objective",
                "measure": "Objective completed",
            },
            "world": {
                "mcp_url": "https://example.com/mcp",
                "operator_token": "test-secret-token",
                "expires_at": (
                    datetime.now(timezone.utc) + timedelta(hours=1)
                ).isoformat(),
            },
            "virtual_now": datetime.now(timezone.utc).isoformat(),
        }

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    async def test_valid_request_is_accepted_and_token_encrypted(self):
        with patch(
            "app.tools.server.verify_world_connection",
            new_callable=AsyncMock,
            return_value=["describe", "status"],
        ):
            result = await start_session(**self.payload)

        self.assertTrue(result["accepted"])

        session = session_store.get_session("test-run-001")
        self.assertIsNotNone(session)
        self.assertNotIn(
            "operator_token",
            session["request"]["world"],
        )
        self.assertNotEqual(
            session["world_token_encrypted"],
            "test-secret-token",
        )
        self.assertEqual(
            session_store.get_world_token("test-run-001"),
            "test-secret-token",
        )

    async def test_duplicate_run_returns_original_response(self):
        with patch(
            "app.tools.server.verify_world_connection",
            new_callable=AsyncMock,
        ) as mock_connect:
            mock_connect.return_value = ["describe"]

            first = await start_session(**self.payload)
            second = await start_session(**self.payload)

        self.assertEqual(first, second)
        self.assertEqual(mock_connect.await_count, 1)

    async def test_expired_token_is_rejected(self):
        self.payload["world"]["expires_at"] = (
            datetime.now(timezone.utc) - timedelta(hours=1)
        ).isoformat()

        with patch(
            "app.tools.server.verify_world_connection",
            new_callable=AsyncMock,
        ) as mock_connect:
            result = await start_session(**self.payload)

        self.assertFalse(result["accepted"])
        self.assertEqual(mock_connect.await_count, 0)
        self.assertIsNone(session_store.get_session("test-run-001"))

    async def test_connection_failure_is_rejected(self):
        with patch(
            "app.tools.server.verify_world_connection",
            new_callable=AsyncMock,
            side_effect=ConnectionError("Connection failed"),
        ):
            result = await start_session(**self.payload)

        self.assertFalse(result["accepted"])
        self.assertIsNone(session_store.get_session("test-run-001"))


if __name__ == "__main__":
    unittest.main()
