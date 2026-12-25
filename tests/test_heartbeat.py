import unittest
from unittest.mock import patch

from app.services import heartbeat


class TestBuildTaskState(unittest.TestCase):

    def test_research_payload(self):
        task = {
            "task_id": "research-001",
            "prospect_id": "prospect-001",
            "task_type": "research",
            "payload": {
                "company": "Test Company",
                "industry": "Technology",
                "needs": ["automation"],
            },
        }

        state = heartbeat.build_task_state(task)

        self.assertEqual(state["event_id"], "research-001")
        self.assertEqual(state["prospect_data"]["company"], "Test Company")

    def test_outreach_payload(self):
        payload = {"research_result": {"company": "Test Company"}}
        task = {
            "task_id": "outreach-001",
            "prospect_id": "prospect-001",
            "task_type": "outreach",
            "payload": payload,
        }

        state = heartbeat.build_task_state(task)

        
        self.assertEqual(state["research_result"], payload["research_result"])

    def test_incoming_message_payload(self):
        task = {
            "task_id": "message-001",
            "task_type": "incoming_message",
            "payload": {
                "message": "I am interested in a demo.",
                "prospect_id": "prospect-001",
            },
        }

        state = heartbeat.build_task_state(task)

        self.assertEqual(state["incoming_message"], "I am interested in a demo.")
        self.assertEqual(state["prospect_id"], "prospect-001")

    def test_pilot_delivery_payload(self):
        payload = {"order_id": "order-001"}
        task = {
            "task_id": "delivery-001",
            "task_type": "pilot_delivery",
            "payload": payload,
        }

        state = heartbeat.build_task_state(task)

        self.assertEqual(state["pilot_delivery_request"], payload)

    def test_unsupported_task_type(self):
        task = {
            "task_id": "unknown-001",
            "task_type": "unknown",
            "payload": {},
        }

        with self.assertRaises(ValueError):
            heartbeat.build_task_state(task)

    def test_payload_must_be_dictionary(self):
        task = {
            "task_id": "invalid-001",
            "task_type": "research",
            "payload": "invalid",
        }

        with self.assertRaises(ValueError):
            heartbeat.build_task_state(task)


class TestRunHeartbeat(unittest.TestCase):

    @patch("app.services.heartbeat.complete_scheduled_task")
    @patch("app.services.heartbeat.complete_event")
    @patch("app.services.heartbeat.operator_graph.invoke")
    @patch("app.services.heartbeat.claim_event", return_value=True)
    @patch("app.services.heartbeat.claim_due_tasks")
    def test_successful_scheduled_task(
        self, mock_due, mock_claim, mock_invoke,
        mock_complete_event, mock_complete_task
    ):
        mock_due.return_value = [{
            "prospect_id": "prospect-001",
            "task_id": "research-001",
            "task_type": "research",
            "payload": {
                "company": "Test Company",
                "industry": "Technology",
                "needs": ["automation"],
            },
        }]
        mock_invoke.return_value = {
            "assigned_agent": "research-agent",
            "errors": [],
        }

        result = heartbeat.run_heartbeat()

        self.assertEqual(result["processed_count"], 1)
        self.assertEqual(result["results"][0]["status"], "completed")
        mock_claim.assert_called_once()
        mock_invoke.assert_called_once()
        mock_complete_event.assert_called_once_with("research-001")
        mock_complete_task.assert_called_once_with("research-001")

    @patch("app.services.heartbeat.fail_event")
    @patch("app.services.heartbeat.fail_scheduled_task")
    @patch("app.services.heartbeat.get_event_status")
    @patch("app.services.heartbeat.claim_event", return_value=False)
    @patch("app.services.heartbeat.claim_due_tasks")
    def test_duplicate_event_does_not_modify_existing_event(
        self, mock_due, mock_claim, mock_status,
        mock_fail_task, mock_fail_event
    ):
        mock_due.return_value = [{
            "task_id": "research-002",
            "task_type": "research",
            "payload": {"company": "Test Company"},
        }]
        mock_status.return_value = {"status": "processing"}

        result = heartbeat.run_heartbeat()

        self.assertEqual(
            result["results"][0]["status"],
            "blocked_duplicate_event",
        )
        mock_fail_task.assert_called_once()
        mock_fail_event.assert_not_called()

    @patch("app.services.heartbeat.fail_event")
    @patch("app.services.heartbeat.fail_scheduled_task")
    @patch("app.services.heartbeat.operator_graph.invoke")
    @patch("app.services.heartbeat.claim_event", return_value=True)
    @patch("app.services.heartbeat.claim_due_tasks")
    def test_graph_error_fails_claimed_event(
        self, mock_due, mock_claim, mock_invoke,
        mock_fail_task, mock_fail_event
    ):
        mock_due.return_value = [{
            "task_id": "research-003",
            "task_type": "research",
            "payload": {},
        }]
        mock_invoke.return_value = {
            "errors": ["Research Agent: No prospect information provided."]
        }

        result = heartbeat.run_heartbeat()

        self.assertEqual(result["results"][0]["status"], "failed")
        mock_fail_event.assert_called_once()
        mock_fail_task.assert_called_once()
class TestHeartbeatSessionSafety(unittest.TestCase):

    @patch("app.services.heartbeat.claim_due_tasks")
    @patch("app.services.heartbeat.get_active_session", return_value=None)
    def test_stopped_session_does_not_claim_tasks(
        self, mock_session, mock_due
    ):
        result = heartbeat.run_heartbeat(
            require_active_session=True
        )

        self.assertEqual(result["processed_count"], 0)
        self.assertEqual(result["results"], [])
        mock_due.assert_not_called()

    @patch("app.services.heartbeat.release_scheduled_task")
    @patch("app.services.heartbeat.get_active_session")
    @patch("app.services.heartbeat.claim_due_tasks")
    def test_remaining_tasks_are_released_after_stop(
        self, mock_due, mock_session, mock_release
    ):
        mock_session.side_effect = [
            {"run_id": "run-001"},
            {"run_id": "run-001"},
            None,
        ]

        mock_due.return_value = [
            {"task_id": "task-001", "task_type": "research", "payload": {}},
            {"task_id": "task-002", "task_type": "research", "payload": {}},
        ]

        with patch(
            "app.services.heartbeat.claim_event",
            return_value=True,
        ), patch(
            "app.services.heartbeat.operator_graph.invoke",
            return_value={"assigned_agent": "research-agent", "errors": []},
        ), patch(
            "app.services.heartbeat.complete_event"
        ), patch(
            "app.services.heartbeat.complete_scheduled_task"
        ):
            result = heartbeat.run_heartbeat(
                require_active_session=True
            )

        self.assertEqual(result["processed_count"], 1)
        self.assertEqual(result["results"][0]["status"], "completed")
        self.assertEqual(
            result["results"][1]["status"],
            "deferred_stopped",
        )
        mock_release.assert_called_once_with("task-002")

if __name__ == "__main__":
    unittest.main()
