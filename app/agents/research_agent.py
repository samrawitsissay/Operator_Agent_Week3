import asyncio
import json

from app.services.prospect_store import create_or_update_prospect
from app.services.world_tools import call_world_tool


def extract_world_data(result):
    """Convert an MCP tool result into JSON-friendly data."""

    if isinstance(result, dict):
        structured = result.get("structuredContent")
        if structured is not None:
            return structured

        content = result.get("content", [])
    else:
        structured = getattr(result, "structuredContent", None)
        if structured is not None:
            return structured

        content = getattr(result, "content", [])

    extracted = []

    for item in content or []:
        value = getattr(item, "text", None)

        if value is None and isinstance(item, dict):
            value = item.get("text")

        if value is None:
            continue

        try:
            extracted.append(json.loads(value))
        except (TypeError, ValueError):
            extracted.append(value)

    if len(extracted) == 1:
        return extracted[0]

    return extracted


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

    crm_data = None
    run_id = state.get("run_id")

    if run_id:
        lead_id = state.get("lead_id")

        if lead_id:
            tool_name = "crm_get_lead"
            arguments = {"lead_id": lead_id}
        else:
            tool_name = "crm_list_leads"
            arguments = {}

        try:
            result = asyncio.run(
                call_world_tool(
                    tool_name,
                    arguments,
                    run_id=run_id,
                )
            )
            crm_data = extract_world_data(result)

        except Exception as exc:
            return {
                "errors": [f"Research Agent: CRM read failed: {exc}"],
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

    if crm_data is not None:
        findings["crm_data"] = crm_data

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

    if crm_data is not None:
        log.append("Sim Hours CRM data retrieved successfully.")

    return {
        "research_result": findings,
        "assigned_agent": "research-agent",
        "next_step": "qualification-agent",
        "execution_log": log,
    }
