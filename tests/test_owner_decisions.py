import unittest
import tempfile
import io
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import patch

from app import owner_decisions
from app.policy import approvals, auth


class TestOwnerDecisionsCLI(unittest.TestCase):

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

        self.approval_id = approvals.request_approval(
            "send_approved_outreach",
            "prospect-001",
            "outreach-agent",
        )

    def tearDown(self):
        approvals.DB_PATH = self.original_db_path
        auth.CREDENTIALS_FILE = self.original_credentials_file
        self.temp_dir.cleanup()

    def test_cli_approves_with_authenticated_owner(self):
        output = io.StringIO()

        with patch(
            "app.owner_decisions.getpass.getpass",
            return_value="test-owner-password-123",
        ):
            with redirect_stdout(output):
                owner_decisions.decide(
                    self.approval_id,
                    "approved",
                )

        self.assertTrue(
            approvals.verify_approval(
                self.approval_id,
                "send_approved_outreach",
                "prospect-001",
                "owner-001",
            )
        )

        self.assertIn("Decision recorded: approved", output.getvalue())
        self.assertIn("Approval verified: True", output.getvalue())
        self.assertIn("Business action executed: False", output.getvalue())

    def test_cli_rejects_with_authenticated_owner(self):
        output = io.StringIO()

        with patch(
            "app.owner_decisions.getpass.getpass",
            return_value="test-owner-password-123",
        ):
            with redirect_stdout(output):
                owner_decisions.decide(
                    self.approval_id,
                    "rejected",
                )

        self.assertFalse(
            approvals.verify_approval(
                self.approval_id,
                "send_approved_outreach",
                "prospect-001",
                "owner-001",
            )
        )

        self.assertIn("Decision recorded: rejected", output.getvalue())
        self.assertIn("Approval verified: False", output.getvalue())

    def test_cli_rejects_already_decided_request(self):
        with patch(
            "app.owner_decisions.getpass.getpass",
            return_value="test-owner-password-123",
        ):
            owner_decisions.decide(
                self.approval_id,
                "approved",
            )

        with self.assertRaises(ValueError):
            owner_decisions.decide(
                self.approval_id,
                "rejected",
            )


if __name__ == "__main__":
    unittest.main()
