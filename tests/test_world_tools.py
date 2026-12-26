import unittest
from unittest.mock import AsyncMock, patch

from app.services.world_tools import call_world_tool


class TestCallWorldTool(unittest.IsolatedAsyncioTestCase):

    @patch("app.services.world_tools._execute_world_tool", new_callable=AsyncMock)
    @patch("app.services.world_tools._get_session_config")
    @patch("app.services.world_tools.get_active_session")
    async def test_explicit_matching_run_id(
        self, mock_session, mock_config, mock_execute
    ):
        mock_session.return_value = {"run_id": "run-123"}
        mock_config.return_value = ("http://test/mcp", "secret")
        mock_execute.return_value = "success"

        result = await call_world_tool(
            "crm_get_lead",
            {"lead_id": "p1"},
            run_id="run-123",
        )

        self.assertEqual(result, "success")
        mock_config.assert_called_once_with("run-123", "owner-001")
        mock_execute.assert_awaited_once()

    @patch("app.services.world_tools._execute_world_tool", new_callable=AsyncMock)
    @patch("app.services.world_tools._get_session_config")
    @patch("app.services.world_tools.get_active_session")
    async def test_mismatched_run_id_rejected(
        self, mock_session, mock_config, mock_execute
    ):
        mock_session.return_value = {"run_id": "run-123"}

        with self.assertRaises(RuntimeError):
            await call_world_tool("crm_get_lead", run_id="run-456")

        mock_config.assert_not_called()
        mock_execute.assert_not_awaited()

    @patch("app.services.world_tools.get_active_session")
    async def test_missing_active_session_rejected(self, mock_session):
        mock_session.return_value = None

        with self.assertRaises(RuntimeError):
            await call_world_tool("crm_get_lead")

    async def test_write_tool_rejected(self):
        with self.assertRaises(ValueError):
            await call_world_tool("crm_upsert_lead")


if __name__ == "__main__":
    unittest.main()
