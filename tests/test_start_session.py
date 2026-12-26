import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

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
            "app.tools.server.validate_mcp_url",
            wraps=__import__(
                "app.services.world_client",
                fromlist=["validate_mcp_url"],
            ).validate_mcp_url,
        ) as mock_validate:
            result = await start_session(**self.payload)

        self.assertTrue(result["accepted"])
        mock_validate.assert_called_once_with("https://example.com/mcp")

        session = session_store.get_session("test-run-001")
        self.assertIsNotNone(session)
        self.assertNotIn("operator_token", session["request"]["world"])
        self.assertNotEqual(
            session["world_token_encrypted"],
            "test-secret-token",
        )
        self.assertEqual(
            session_store.get_world_token("test-run-001"),
            "test-secret-token",
        )

    async def test_duplicate_run_returns_original_response(self):
        first = await start_session(**self.payload)
        second = await start_session(**self.payload)

        self.assertTrue(first["accepted"])
        self.assertEqual(first, second)

    async def test_expired_token_is_rejected(self):
        self.payload["world"]["expires_at"] = (
            datetime.now(timezone.utc) - timedelta(hours=1)
        ).isoformat()

        result = await start_session(**self.payload)

        self.assertFalse(result["accepted"])
        self.assertIsNone(session_store.get_session("test-run-001"))

    async def test_invalid_mcp_url_is_rejected(self):
        self.payload["world"]["mcp_url"] = "not-a-valid-url"

        result = await start_session(**self.payload)

        self.assertFalse(result["accepted"])
        self.assertIsNone(session_store.get_session("test-run-001"))


if __name__ == "__main__":
    unittest.main()
