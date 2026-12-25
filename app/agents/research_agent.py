
from app.services.prospect_store import create_or_update_prospect


def research_agent(state: dict) -> dict:
    prospect = state.get("prospect_data", {})

    if not prospect:
        return {
            "errors": ["Research Agent: No prospect information provided."],
            "next_step": "stop",
        }

    prospect_id = state.get("prospect_id")

    if not prospect_id:
        return {
            "errors": ["Research Agent: Prospect ID is required for persistence."],
            "next_step": "stop",
        }

    company = prospect.get("company", "Unknown company")
    industry = prospect.get("industry", "Unknown industry")
    needs = prospect.get("needs", [])
    budget = prospect.get("budget", "Not disclosed")
    objections = prospect.get("objections", [])

    findings = {
        "company": company,
        "industry": industry,
        "identified_needs": needs,
        "budget": budget,
        "known_objections": objections,
        "potential_fit": bool(needs),
        "research_status": "completed",
    }

    create_or_update_prospect(
        prospect_id=prospect_id,
        updates={
            "prospect_data": prospect,
            "research_result": findings,
        },
        stage="research_completed",
    )

    log = list(state.get("execution_log", []))
    log.append(f"Research Agent completed research for {company}.")
    log.append(f"Research results saved for prospect {prospect_id}.")

    return {
        "research_result": findings,
        "assigned_agent": "research-agent",
        "next_step": "qualification-agent",
        "execution_log": log,
    }
