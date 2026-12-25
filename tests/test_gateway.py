import unittest
import tempfile
from pathlib import Path

from app.policy import approvals, auth
from app.policy.engine import ActionTier
from app.policy.gateway import authorize_action
from app.policy.approvals import (
    request_approval,
    decide_approval,
    initialize_approval_store,
)
from app.policy.opt_outs import (
    initialize_opt_out_store,
    opt_out_prospect,
)


class TestPolicyGateway(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()

        cls.original_db_path = approvals.DB_PATH
        cls.original_credentials_file = auth.CREDENTIALS_FILE

        approvals.DB_PATH = Path(cls.temp_dir.name) / "gateway_test.db"
        auth.CREDENTIALS_FILE = (
            Path(cls.temp_dir.name) / "owner_credentials.json"
        )

        initialize_approval_store()
        initialize_opt_out_store()

        auth.create_owner_credentials(
            "test-owner-password-123",
            "owner-001",
        )
        cls.session_token = auth.authenticate_owner(
            "test-owner-password-123"
        )

    @classmethod
    def tearDownClass(cls):
        auth.revoke_owner_session(cls.session_token)
        approvals.DB_PATH = cls.original_db_path
        auth.CREDENTIALS_FILE = cls.original_credentials_file
        cls.temp_dir.cleanup()

    def test_opted_out_prospect_is_blocked(self):
        prospect_id = "gateway-opted-out-test"
        opt_out_prospect(prospect_id, source="unit_test")

        result = authorize_action(
            action="send_approved_outreach",
            resource_id=prospect_id,
            agent_id="outreach-agent",
            prospect_opted_out=False,
        )

        self.assertFalse(result.allowed)
        self.assertEqual(result.tier, ActionTier.NEVER)

    def test_outreach_without_approval_is_blocked(self):
        result = authorize_action(
            action="send_approved_outreach",
            resource_id="gateway-normal-test",
            agent_id="outreach-agent",
        )

        self.assertFalse(result.allowed)
        self.assertEqual(result.tier, ActionTier.APPROVAL)

    def test_verified_owner_approval_is_allowed(self):
        prospect_id = "gateway-approved-test"

        approval_id = request_approval(
            action="send_approved_outreach",
            resource_id=prospect_id,
            requested_by="outreach-agent",
        )

        decide_approval(
            approval_id=approval_id,
            decision="approved",
            session_token=self.session_token,
        )

        result = authorize_action(
            action="send_approved_outreach",
            resource_id=prospect_id,
            agent_id="outreach-agent",
            approval_id=approval_id,
        )

        self.assertTrue(result.allowed)
        self.assertEqual(result.tier, ActionTier.APPROVAL)


if __name__ == "__main__":
    unittest.main()
