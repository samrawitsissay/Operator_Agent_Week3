
import tempfile
import unittest
from pathlib import Path

from app.policy import approvals
from app.services import prospect_store
from app.agents.outreach_agent import outreach_agent


class TestOutreachAgent(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = approvals.DB_PATH
        approvals.DB_PATH = Path(self.temp_dir.name) / "test.db"

        approvals.initialize_approval_store()
        prospect_store.initialize_prospect_store()

        self.prospect_id = "outreach-test-001"

        prospect_store.create_or_update_prospect(
            prospect_id=self.prospect_id,
            updates={
                "prospect_data": {
                    "company": "Test Company"
                },
                "research_result": {
                    "company": "Test Company",
                    "identified_needs": ["Workflow automation"],
                    "potential_fit": True,
                },
            },
            stage="qualified",
        )

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_outreach_draft_is_persisted(self):
        state = {
            "prospect_id": self.prospect_id,
            "research_result": {
                "company": "Test Company",
                "identified_needs": ["Workflow automation"],
                "known_objections": [],
                "potential_fit": True,
            },
            "execution_log": [],
        }

        result = outreach_agent(state)

        saved = prospect_store.get_prospect(self.prospect_id)

        self.assertEqual(saved["stage"], "outreach_drafted")
        self.assertIn("draft_message", saved["state"])
        self.assertIn(
            "Workflow automation",
            saved["state"]["draft_message"],
        )
        self.assertEqual(
            saved["state"]["outreach_status"],
            "awaiting_approval",
        )
        self.assertEqual(
            saved["state"]["proposed_action"],
            "send_approved_outreach",
        )
        self.assertTrue(saved["state"]["draft_created_at"])

        self.assertEqual(
            result["outreach_status"],
            "awaiting_approval",
        )
        self.assertEqual(
            result["next_step"],
            "owner_review",
        )

    def test_missing_prospect_id_is_rejected(self):
        result = outreach_agent({
            "research_result": {
                "company": "Test Company",
                "identified_needs": ["Workflow automation"],
                "potential_fit": True,
            },
        })

        self.assertTrue(result["errors"])
        self.assertEqual(result["next_step"], "stop")

    def test_no_product_fit_does_not_create_draft(self):
        result = outreach_agent({
            "prospect_id": self.prospect_id,
            "research_result": {
                "company": "Test Company",
                "identified_needs": [],
                "known_objections": [],
                "potential_fit": False,
            },
        })

        saved = prospect_store.get_prospect(self.prospect_id)

        self.assertEqual(result["draft_message"], "")
        self.assertFalse(
            "draft_message" in saved["state"]
        )
        self.assertEqual(saved["stage"], "qualified")


if __name__ == "__main__":
    unittest.main()
