import unittest

from app.agents.qualification_agent import qualification_agent


class TestQualificationAgent(unittest.TestCase):

    def test_prospect_with_relevant_needs_is_qualified(self):
        result = qualification_agent({
            "prospect_id": "prospect-001",
            "research_result": {
                "company": "Example Company",
                "identified_needs": ["Reduce delivery delays"],
                "potential_fit": True,
                "budget": "Not disclosed",
            },
        })

        self.assertEqual(
            result["qualification_status"],
            "qualified",
        )
        self.assertTrue(
            result["qualification_result"]["requires_further_discovery"]
        )

    def test_missing_needs_require_more_information(self):
        result = qualification_agent({
            "prospect_id": "prospect-002",
            "research_result": {
                "company": "Example Company",
                "identified_needs": [],
                "potential_fit": False,
            },
        })

        self.assertEqual(
            result["qualification_status"],
            "needs_more_information",
        )

    def test_missing_research_returns_error(self):
        result = qualification_agent({
            "prospect_id": "prospect-003",
            "research_result": {},
        })

        self.assertIn("errors", result)

    def test_invalid_needs_format_returns_error(self):
        result = qualification_agent({
            "prospect_id": "prospect-004",
            "research_result": {
                "company": "Example Company",
                "identified_needs": "Reduce delivery delays",
                "potential_fit": True,
            },
        })

        self.assertIn("errors", result)

    def test_undisclosed_budget_is_not_treated_as_zero(self):
        result = qualification_agent({
            "prospect_id": "prospect-005",
            "research_result": {
                "company": "Example Company",
                "identified_needs": ["Improve workflow"],
                "potential_fit": True,
                "budget": "Not disclosed",
            },
        })

        self.assertEqual(
            result["qualification_result"]["budget"],
            "Not disclosed",
        )
        self.assertEqual(
            result["qualification_status"],
            "qualified",
        )


if __name__ == "__main__":
    unittest.main()
