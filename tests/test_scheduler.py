import unittest
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from app.services.scheduler import (
    initialize_scheduler,
    schedule_task,
    claim_due_tasks,
    complete_scheduled_task,
    fail_scheduled_task,
    release_scheduled_task,
    get_scheduled_task,
)
import app.policy.approvals as approvals
from app.services.scheduler import (
    initialize_scheduler,
    schedule_task,
    claim_due_tasks,
    complete_scheduled_task,
    fail_scheduled_task,
    get_scheduled_task,
)


class TestScheduler(unittest.TestCase):

    def setUp(self):
        self.original_db_path = approvals.DB_PATH
        self.temp_dir = tempfile.TemporaryDirectory()
        approvals.DB_PATH = Path(self.temp_dir.name) / "test_scheduler.db"
        initialize_scheduler()

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_task_can_be_scheduled_and_retrieved(self):
        run_at = datetime.now(timezone.utc).isoformat()

        task_id = schedule_task(
            "research",
            {"company": "Test Company"},
            run_at,
        )

        task = get_scheduled_task(task_id)

        self.assertEqual(task["status"], "pending")
        self.assertEqual(task["task_type"], "research")
        self.assertEqual(task["payload"]["company"], "Test Company")

    def test_future_task_is_not_claimed(self):
        future = (
            datetime.now(timezone.utc) + timedelta(hours=1)
        ).isoformat()

        schedule_task("research", {}, future)

        tasks = claim_due_tasks()

        self.assertEqual(tasks, [])

    def test_due_task_can_be_claimed_once(self):
        past = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        ).isoformat()

        task_id = schedule_task("research", {}, past)

        first_claim = claim_due_tasks()
        second_claim = claim_due_tasks()

        self.assertEqual(len(first_claim), 1)
        self.assertEqual(first_claim[0]["task_id"], task_id)
        self.assertEqual(second_claim, [])

    def test_claimed_task_can_be_completed(self):
        past = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        ).isoformat()

        task_id = schedule_task("research", {}, past)
        claim_due_tasks()

        self.assertTrue(complete_scheduled_task(task_id))
        self.assertEqual(
            get_scheduled_task(task_id)["status"],
            "completed",
        )

    def test_claimed_task_can_be_marked_failed(self):
        past = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        ).isoformat()

        task_id = schedule_task("research", {}, past)
        claim_due_tasks()

        self.assertTrue(fail_scheduled_task(task_id, "Test failure"))

        task = get_scheduled_task(task_id)
        self.assertEqual(task["status"], "failed")
        self.assertEqual(task["error"], "Test failure")
    def test_claimed_task_can_be_released(self):
        past = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        ).isoformat()

        task_id = schedule_task("research", {}, past)
        claim_due_tasks()

        self.assertEqual(
            get_scheduled_task(task_id)["status"],
            "claimed",
        )

        self.assertTrue(release_scheduled_task(task_id))

        self.assertEqual(
            get_scheduled_task(task_id)["status"],
            "pending",
        )

        self.assertFalse(release_scheduled_task(task_id))
    def test_timezone_is_required(self):
        with self.assertRaises(ValueError):
            schedule_task("research", {}, "2026-12-25T10:00:00")


if __name__ == "__main__":
    unittest.main()
