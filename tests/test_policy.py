import unittest

from app.policy.engine import evaluate_action, ActionTier


class TestPolicyEngine(unittest.TestCase):

    def test_research_is_allowed(self):
        result = evaluate_action("research_prospect")
        self.assertTrue(result.allowed)

    def test_discount_requires_approval(self):
        result = evaluate_action("offer_discount")
        self.assertFalse(result.allowed)
        self.assertEqual(result.tier, ActionTier.APPROVAL)

    def test_opted_out_prospect_is_blocked(self):
        result = evaluate_action(
            "send_approved_outreach",
            prospect_opted_out=True
        )
        self.assertFalse(result.allowed)
        self.assertEqual(result.tier, ActionTier.NEVER)

    def test_unknown_action_is_blocked(self):
        result = evaluate_action("unknown_action")
        self.assertFalse(result.allowed)

    def test_unsupported_claim_is_blocked(self):
        result = evaluate_action(
            "prepare_draft",
            contains_unsupported_claim=True
        )
        self.assertFalse(result.allowed)

    def test_outreach_without_approval_is_blocked(self):
        result = evaluate_action("send_approved_outreach")
        self.assertFalse(result.allowed)
        self.assertEqual(result.tier, ActionTier.APPROVAL)

    def test_outreach_with_verified_approval_is_allowed(self):
        result = evaluate_action(
            "send_approved_outreach",
            owner_approval_verified=True
        )
        self.assertTrue(result.allowed)


if __name__ == "__main__":
    unittest.main()
