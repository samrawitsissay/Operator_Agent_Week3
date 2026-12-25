
from datetime import datetime, timezone

from app.services.prospect_store import create_or_update_prospect


def outreach_agent(state: dict) -> dict:
    research = state.get("research_result", {})

    if not research:
        return {
            "errors": ["Outreach Agent: Research results are missing."]
        }

    prospect_id = state.get("prospect_id")

    if not prospect_id:
        return {
            "errors": [
                "Outreach Agent: Prospect ID is required for persistence."
            ],
            "next_step": "stop",
        }

    company = research.get("company", "Unknown company")
    needs = research.get("identified_needs", [])
    objections = research.get("known_objections", [])

    if not research.get("potential_fit"):
        return {
            "draft_message": "",
            "next_step": "lead_review",
            "errors": [f"No clear product fit for {company}."]
        }

    needs_text = ", ".join(needs) if needs else "your workflow needs"

    objection_text = (
        f"We also understand your concern about {objections[0]}."
        if objections else ""
    )

    draft = (
        f"Hello {company} team,\n\n"
        f"We noticed that your team may be interested in "
        f"improving {needs_text}.\n\n"
        f"Our team would like to explore whether our verified "
        f"delivery and workflow solutions could help. "
        f"{objection_text}\n\n"
        f"Would you be open to discussing your current needs "
        f"and possible next steps?\n\n"
        f"Best regards,\n"
        f"Operator Agent Team"
    )

    draft_created_at = datetime.now(timezone.utc).isoformat()

    create_or_update_prospect(
        prospect_id=prospect_id,
        updates={
            "draft_message": draft,
            "proposed_action": "send_approved_outreach",
            "outreach_status": "awaiting_approval",
            "draft_created_at": draft_created_at,
        },
        stage="outreach_drafted",
    )

    log = list(state.get("execution_log", []))
    log.append(f"Outreach Agent prepared a draft for {company}.")
    log.append(
        f"Outreach draft saved for prospect {prospect_id}."
    )

    return {
        "draft_message": draft,
        "proposed_action": "send_approved_outreach",
        "outreach_status": "awaiting_approval",
        "next_step": "owner_review",
       
        "execution_log": log,
    }
