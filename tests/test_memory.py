import unittest
import tempfile
from pathlib import Path

import app.policy.approvals as approvals
from app.memory import store


class TestMemoryStore(unittest.TestCase):

    def setUp(self):
        self.original_db_path = approvals.DB_PATH
        self.temp_dir = tempfile.TemporaryDirectory()
        approvals.DB_PATH = Path(self.temp_dir.name) / "test_memory.db"
        store.initialize_memory_store()

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_memory_can_be_saved_and_retrieved(self):
        memory_id = store.save_memory(
            scope="owner",
            scope_key="owner-test",
            memory_key="approval_policy",
            value={"requires_approval": True},
            source_type="owner_instruction",
            source_ref="test-policy-001",
            recorded_by="owner-test",
            confidence=1.0,
        )

        result = store.get_memory(
            "owner", "owner-test", "approval_policy"
        )

        self.assertEqual(result["memory_id"], memory_id)
        self.assertEqual(result["value"], {"requires_approval": True})
        self.assertEqual(result["source_type"], "owner_instruction")
        self.assertEqual(result["source_ref"], "test-policy-001")
        self.assertEqual(result["recorded_by"], "owner-test")

    def test_memory_history_is_preserved(self):
        for value in ["first decision", "updated decision"]:
            store.save_memory(
                scope="owner",
                scope_key="owner-test",
                memory_key="policy",
                value=value,
                source_type="owner_instruction",
                source_ref="policy-history-test",
                recorded_by="owner-test",
            )

        latest = store.get_memory("owner", "owner-test", "policy")
        history = store.list_memories("owner", "owner-test")

        self.assertEqual(latest["value"], "updated decision")
        self.assertEqual(len(history), 2)

    def test_memory_scopes_are_isolated(self):
        store.save_memory(
            scope="prospect",
            scope_key="prospect-001",
            memory_key="status",
            value="interested",
            source_type="conversation",
            source_ref="message-001",
            recorded_by="conversation-agent",
        )

        self.assertIsNotNone(
            store.get_memory("prospect", "prospect-001", "status")
        )
        self.assertIsNone(
            store.get_memory("prospect", "prospect-002", "status")
        )

    def test_invalid_scope_is_rejected(self):
        with self.assertRaises(ValueError):
            store.save_memory(
                scope="unknown",
                scope_key="test",
                memory_key="policy",
                value="anything",
                source_type="owner_instruction",
                source_ref="test-source",
                recorded_by="owner-test",
            )

    def test_invalid_confidence_is_rejected(self):
        with self.assertRaises(ValueError):
            store.save_memory(
                scope="owner",
                scope_key="owner-test",
                memory_key="policy",
                value="anything",
                source_type="owner_instruction",
                source_ref="test-source",
                recorded_by="owner-test",
                confidence=1.5,
            )


if __name__ == "__main__":
    unittest.main()
