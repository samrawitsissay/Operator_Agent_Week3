import asyncio
from datetime import datetime, timezone

from app.services.prospect_store import create_or_update_prospect
from app.policy.gateway import authorize_action
from app.services.world_tools import call_world_write


def outreach_agent(state: dict) -> dict:
    research = state.get("research_result", {})

    if not research:
        return {"errors": ["Outreach Agent: Research results are missing."]}

    prospect_id = state.get("prospect_id")

    if not prospect_id:
        return {
            "errors": ["Outreach Agent: Prospect ID is required."],
            "next_step": "stop",
        }

    company = research.get("company", "Unknown company")
    needs = research.get("identified_needs", [])
    objections = research.get("known_objections", [])

    if not research.get("potential_fit"):
        return {
            "draft_message": "",
            "next_step": "lead_review",
            "errors": [f"No clear product fit for {company}."],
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
        f"Best regards,\nOperator Agent Team"
    )

    create_or_update_prospect(
        prospect_id=prospect_id,
        updates={
            "draft_message": draft,
            "proposed_action": "send_approved_outreach",
            "outreach_status": "awaiting_approval",
            "draft_created_at": datetime.now(timezone.utc).isoformat(),
        },
        stage="outreach_drafted",
    )

    result = {
        "draft_message": draft,
        "proposed_action": "send_approved_outreach",
        "outreach_status": "awaiting_approval",
        "next_step": "owner_review",
    }

    approval_id = state.get("approval_id")

    # Draft-only behavior remains the default.
    if not approval_id:
        return result

    run_id = state.get("run_id")
    channel_id = state.get("channel_id")
    message_format = state.get("format")
    recipient = state.get("to")

    if not all([run_id, channel_id, message_format, recipient]):
        return {
            **result,
            "errors": [
                "Approved send requires run_id, channel_id, format, and recipient."
            ],
        }

    decision = authorize_action(
        action="send_approved_outreach",
        resource_id=prospect_id,
        agent_id="outreach-agent",
        approval_id=approval_id,
    )

    if not decision.allowed:
        return {
            **result,
            "errors": [f"Outreach blocked: {decision.reason}"],
            "outreach_status": "blocked",
        }

    event_id = state.get("event_id", "outreach")
    idempotency_key = f"{run_id}:outreach:{prospect_id}:{event_id}"

    try:
        asyncio.run(
            call_world_write(
                "world_channel_send",
                {
                    "channel_id": channel_id,
                    "format": message_format,
                    "payload": {"text": draft},
                    "to": recipient,
                },
                run_id=run_id,
                idempotency_key=idempotency_key,
            )
        )
    except Exception as exc:
        return {
            **result,
            "errors": [f"Outreach send failed: {exc}"],
            "outreach_status": "send_failed",
        }

    create_or_update_prospect(
        prospect_id=prospect_id,
        updates={"outreach_status": "sent"},
        stage="outreach_sent",
    )

    return {
        **result,
        "outreach_status": "sent",
        "next_step": "sent",
    }
