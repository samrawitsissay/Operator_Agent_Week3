import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from app.services import prospect_store
from app.policy import approvals
from app.services import scheduler, event_store, heartbeat
from app.memory import store as memory_store


class TestHeartbeatIntegration(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = approvals.DB_PATH
        approvals.DB_PATH = Path(self.temp_dir.name) / "integration.db"

        approvals.initialize_approval_store()
        scheduler.initialize_scheduler()
        event_store.initialize_event_store()
        memory_store.initialize_memory_store()
        prospect_store.initialize_prospect_store()

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_scheduled_research_runs_through_real_graph(self):
        run_at = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        ).isoformat()

        task_id = scheduler.schedule_task(
            task_type="research",
            payload={
                "prospect_id": "prospect-001",
                "company": "Integration Test Company",
                "industry": "Technology",
                "needs": ["workflow automation"],
                "budget": "Not disclosed",
                "objections": [],
            },
            run_at=run_at,
        )

        before = scheduler.get_scheduled_task(task_id)
        self.assertEqual(before["status"], "pending")

        result = heartbeat.run_heartbeat()

        self.assertEqual(result["processed_count"], 1)
        self.assertEqual(
            result["results"][0]["status"],
            "completed",
            msg=str(result["results"]),
        )
        self.assertEqual(
            result["results"][0]["assigned_agent"],
            "research-agent",
        )

        after = scheduler.get_scheduled_task(task_id)
        self.assertEqual(after["status"], "completed")

        event = event_store.get_event_status(task_id)
        self.assertEqual(event["status"], "completed")

        second_result = heartbeat.run_heartbeat()
        self.assertEqual(second_result["processed_count"], 0)

    def test_invalid_research_task_is_marked_failed(self):
        run_at = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        ).isoformat()

        task_id = scheduler.schedule_task(
            task_type="research",
            payload={},
            run_at=run_at,
        )

        result = heartbeat.run_heartbeat()

        self.assertEqual(result["processed_count"], 1)
        self.assertEqual(result["results"][0]["status"], "failed")

        task = scheduler.get_scheduled_task(task_id)
        self.assertEqual(task["status"], "failed")

        event = event_store.get_event_status(task_id)
        self.assertEqual(event["status"], "failed")


if __name__ == "__main__":
    unittest.main()
