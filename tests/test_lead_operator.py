import unittest
import tempfile
from pathlib import Path

import app.policy.approvals as approvals
from app.agents.lead_operator import lead_operator_agent
from app.memory.store import initialize_memory_store, save_memory


class TestLeadOperator(unittest.TestCase):

    def setUp(self):
        self.original_db_path = approvals.DB_PATH
        self.temp_dir = tempfile.TemporaryDirectory()
        approvals.DB_PATH = Path(self.temp_dir.name) / "test_lead.db"
        initialize_memory_store()

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_lead_operator_retrieves_owner_memory(self):
        save_memory(
            scope="owner",
            scope_key="owner-001",
            memory_key="approval_policy",
            value={"requires_approval": True},
            source_type="owner_instruction",
            source_ref="test-owner-policy",
            recorded_by="owner-001",
        )

        result = lead_operator_agent({"task_type": "research"})

        self.assertEqual(result["assigned_agent"], "research-agent")
        self.assertEqual(len(result["owner_memories"]), 1)
        self.assertEqual(
            result["owner_memories"][0]["memory_key"],
            "approval_policy",
        )

    def test_unknown_task_is_rejected(self):
        result = lead_operator_agent({"task_type": "unknown"})

        self.assertEqual(result["next_step"], "stop")
        self.assertTrue(result["errors"])

    def test_prospect_memory_is_not_loaded_as_owner_memory(self):
        save_memory(
            scope="prospect",
            scope_key="prospect-001",
            memory_key="interest",
            value="interested",
            source_type="conversation",
            source_ref="message-001",
            recorded_by="conversation-agent",
        )

        result = lead_operator_agent({"task_type": "outreach"})

        self.assertEqual(result["owner_memories"], [])


if __name__ == "__main__":
    unittest.main()
