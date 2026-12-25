import unittest
import tempfile
from pathlib import Path

import app.policy.approvals as approvals
from app.services import prospect_store


class TestProspectStore(unittest.TestCase):

    def setUp(self):
        self.original_db_path = approvals.DB_PATH
        self.temp_dir = tempfile.TemporaryDirectory()
        approvals.DB_PATH = Path(self.temp_dir.name) / "test_prospects.db"
        prospect_store.initialize_prospect_store()

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_create_and_retrieve_prospect(self):
        result = prospect_store.create_or_update_prospect(
            "prospect-001",
            {"company": "Example Company"},
        )

        self.assertEqual(result["prospect_id"], "prospect-001")
        self.assertEqual(result["stage"], "new")
        self.assertEqual(
            result["state"]["company"],
            "Example Company",
        )

    def test_updates_preserve_existing_fields(self):
        prospect_store.create_or_update_prospect(
            "prospect-001",
            {"company": "Example Company"},
        )

        result = prospect_store.create_or_update_prospect(
            "prospect-001",
            {"research_status": "completed"},
            stage="research_completed",
        )

        self.assertEqual(result["stage"], "research_completed")
        self.assertEqual(result["state"]["company"], "Example Company")
        self.assertEqual(
            result["state"]["research_status"],
            "completed",
        )

    def test_stage_can_be_updated(self):
        prospect_store.create_or_update_prospect(
            "prospect-001",
            {"company": "Example Company"},
        )

        result = prospect_store.update_prospect_stage(
            "prospect-001",
            "qualified",
            {"qualification_status": "qualified"},
        )

        self.assertEqual(result["stage"], "qualified")
        self.assertEqual(
            result["state"]["qualification_status"],
            "qualified",
        )

    def test_prospects_can_be_filtered_by_stage(self):
        prospect_store.create_or_update_prospect(
            "prospect-001",
            {"company": "Company A"},
            stage="qualified",
        )

        prospect_store.create_or_update_prospect(
            "prospect-002",
            {"company": "Company B"},
            stage="new",
        )

        results = prospect_store.list_prospects("qualified")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["prospect_id"], "prospect-001")

    def test_missing_prospect_returns_none(self):
        result = prospect_store.get_prospect("prospect-999")
        self.assertIsNone(result)

    def test_invalid_stage_is_rejected(self):
        with self.assertRaises(ValueError):
            prospect_store.create_or_update_prospect(
                "prospect-001",
                {"company": "Example Company"},
                stage="invalid_stage",
            )

    def test_missing_prospect_cannot_change_stage(self):
        with self.assertRaises(ValueError):
            prospect_store.update_prospect_stage(
                "prospect-999",
                "qualified",
            )

    def test_missing_prospect_id_is_rejected(self):
        with self.assertRaises(ValueError):
            prospect_store.create_or_update_prospect(
                "",
                {"company": "Example Company"},
            )


if __name__ == "__main__":
    unittest.main()
