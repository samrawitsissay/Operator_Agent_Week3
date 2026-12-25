import unittest
import tempfile
from pathlib import Path

from app.policy import approvals, auth


class TestApprovalStore(unittest.TestCase):

    def setUp(self):
        self.original_db_path = approvals.DB_PATH
        self.original_credentials_file = auth.CREDENTIALS_FILE

        self.temp_dir = tempfile.TemporaryDirectory()
        approvals.DB_PATH = Path(self.temp_dir.name) / "test.db"
        auth.CREDENTIALS_FILE = (
            Path(self.temp_dir.name) / "owner_credentials.json"
        )

        approvals.initialize_approval_store()

        auth.create_owner_credentials(
            "test-owner-password-123",
            "owner-001",
        )
        self.session_token = auth.authenticate_owner(
            "test-owner-password-123"
        )

    def tearDown(self):
        auth.revoke_owner_session(self.session_token)
        approvals.DB_PATH = self.original_db_path
        auth.CREDENTIALS_FILE = self.original_credentials_file
        self.temp_dir.cleanup()

    def test_new_approval_is_pending(self):
        approval_id = approvals.request_approval(
            "send_approved_outreach",
            "prospect-001",
            "outreach-agent",
        )

        self.assertFalse(approvals.verify_approval(
            approval_id,
            "send_approved_outreach",
            "prospect-001",
            "owner-001",
        ))

    def test_approved_request_is_verified(self):
        approval_id = approvals.request_approval(
            "send_approved_outreach",
            "prospect-001",
            "outreach-agent",
        )

        approvals.decide_approval(
            approval_id, "approved", self.session_token
        )

        self.assertTrue(approvals.verify_approval(
            approval_id,
            "send_approved_outreach",
            "prospect-001",
            "owner-001",
        ))

    def test_wrong_prospect_is_rejected(self):
        approval_id = approvals.request_approval(
            "send_approved_outreach",
            "prospect-001",
            "outreach-agent",
        )

        approvals.decide_approval(
            approval_id, "approved", self.session_token
        )

        self.assertFalse(approvals.verify_approval(
            approval_id,
            "send_approved_outreach",
            "prospect-002",
            "owner-001",
        ))

    def test_rejected_request_is_not_verified(self):
        approval_id = approvals.request_approval(
            "send_approved_outreach",
            "prospect-001",
            "outreach-agent",
        )

        approvals.decide_approval(
            approval_id, "rejected", self.session_token
        )

        self.assertFalse(approvals.verify_approval(
            approval_id,
            "send_approved_outreach",
            "prospect-001",
            "owner-001",
        ))

    def test_second_decision_is_rejected(self):
        approval_id = approvals.request_approval(
            "send_approved_outreach",
            "prospect-001",
            "outreach-agent",
        )

        approvals.decide_approval(
            approval_id, "approved", self.session_token
        )

        with self.assertRaises(ValueError):
            approvals.decide_approval(
                approval_id, "rejected", self.session_token
            )

    def test_invalid_session_cannot_decide_approval(self):
        approval_id = approvals.request_approval(
            "send_approved_outreach",
            "prospect-001",
            "outreach-agent",
        )

        with self.assertRaises(PermissionError):
            approvals.decide_approval(
                approval_id, "approved", "invalid-session"
            )


if __name__ == "__main__":
    unittest.main()
