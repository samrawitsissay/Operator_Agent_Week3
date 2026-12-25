
from app.services.prospect_store import create_or_update_prospect


def qualification_agent(state: dict) -> dict:
    research = state.get("research_result", {})

    if not isinstance(research, dict) or not research:
        return {
            "errors": ["Qualification Agent: Research results are missing."],
            "next_step": "stop",
        }

    prospect_id = state.get("prospect_id")

    if not prospect_id:
        return {
            "errors": ["Qualification Agent: Prospect ID is required for persistence."],
            "next_step": "stop",
        }

    needs = research.get("identified_needs", [])
    company = research.get("company", "Unknown company")
    potential_fit = research.get("potential_fit", False)

    if not isinstance(needs, list):
        return {
            "errors": ["Qualification Agent: Identified needs must be a list."],
            "next_step": "stop",
        }

    if not potential_fit or not needs:
        status = "needs_more_information"
        next_step = "stop"
        reason = (
            "No verified relevant need has been established. "
            "Additional information is required."
        )
        lifecycle_stage = "research_completed"
    else:
        status = "qualified"
        next_step = "outreach-agent"
        reason = (
            "The available research identifies at least one relevant need. "
            "Further discovery is still required before commitments."
        )
        lifecycle_stage = "qualified"

    qualification = {
        "prospect_id": prospect_id,
        "company": company,
        "status": status,
        "reason": reason,
        "identified_needs": needs,
        "budget": research.get("budget", "Not disclosed"),
        "requires_further_discovery": True,
    }

    create_or_update_prospect(
        prospect_id=prospect_id,
        updates={
            "qualification_result": qualification,
            "qualification_status": status,
        },
        stage=lifecycle_stage,
    )

    log = list(state.get("execution_log", []))
    log.append(
        f"Qualification Agent classified {company}: {status}."
    )
    log.append(f"Qualification results saved for prospect {prospect_id}.")

    return {
        "qualification_result": qualification,
        "qualification_status": status,
        "next_step": next_step,
        "execution_log": log,
    }
