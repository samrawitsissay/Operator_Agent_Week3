import unittest
from unittest.mock import patch, AsyncMock

from app.agents.conversation_agent import conversation_agent


class TestConversationAgentWorldOptOut(unittest.TestCase):

    @patch("app.agents.conversation_agent.opt_out_prospect")
    @patch("app.agents.conversation_agent.call_world_write", new_callable=AsyncMock)
    def test_opt_out_writes_to_world(self, mock_write, mock_local):
        state = {
            "incoming_message": "Please unsubscribe me",
            "prospect_id": "prospect-1",
            "person_id": "person-1",
            "run_id": "run-123",
            "event_id": "event-1",
        }

        result = conversation_agent(state)

        self.assertTrue(result["conversation_result"]["opted_out"])
        self.assertTrue(result["conversation_result"]["world_opt_out_recorded"])
        mock_local.assert_called_once()
        mock_write.assert_awaited_once()

        args = mock_write.await_args
        self.assertEqual(args.args[0], "crm_record_opt_out")
        self.assertEqual(args.args[1]["person_id"], "person-1")
        self.assertEqual(args.kwargs["run_id"], "run-123")
        self.assertEqual(
            args.kwargs["idempotency_key"],
            "run-123:opt-out:person-1:event-1",
        )

    @patch("app.agents.conversation_agent.opt_out_prospect")
    @patch("app.agents.conversation_agent.call_world_write", new_callable=AsyncMock)
    def test_missing_person_id_blocks_remote_write(self, mock_write, mock_local):
        result = conversation_agent({
            "incoming_message": "Stop contacting me",
            "prospect_id": "prospect-1",
            "run_id": "run-123",
        })

        self.assertTrue(result["errors"])
        mock_local.assert_called_once()
        mock_write.assert_not_awaited()

    @patch("app.agents.conversation_agent.opt_out_prospect")
    @patch("app.agents.conversation_agent.call_world_write", new_callable=AsyncMock)
    def test_local_only_opt_out_still_works(self, mock_write, mock_local):
        result = conversation_agent({
            "incoming_message": "Unsubscribe",
            "prospect_id": "prospect-1",
        })

        self.assertTrue(result["conversation_result"]["opted_out"])
        mock_local.assert_called_once()
        mock_write.assert_not_awaited()

    @patch("app.agents.conversation_agent.opt_out_prospect")
    @patch("app.agents.conversation_agent.call_world_write", new_callable=AsyncMock)
    def test_remote_failure_keeps_local_suppression(self, mock_write, mock_local):
        mock_write.side_effect = RuntimeError("Remote unavailable")

        result = conversation_agent({
            "incoming_message": "Remove me",
            "prospect_id": "prospect-1",
            "person_id": "person-1",
            "run_id": "run-123",
            "event_id": "event-1",
        })

        self.assertTrue(result["errors"])
        mock_local.assert_called_once()


if __name__ == "__main__":
    unittest.main()
