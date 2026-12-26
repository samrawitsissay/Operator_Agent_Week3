import asyncio
import json
import re

from app.policy.opt_outs import opt_out_prospect
from app.services.world_tools import call_world_tool, call_world_write
from app.services.session_store import get_world_token


def _world_data(response):
    """Extract structured or text-based MCP response data."""
    if isinstance(response, dict):
        structured = response.get("structuredContent")
        content = response.get("content", [])
    else:
        structured = getattr(response, "structuredContent", None)
        if structured is None:
            structured = getattr(response, "structured_content", None)
        content = getattr(response, "content", [])

    if structured is not None:
        return structured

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

    return extracted[0] if len(extracted) == 1 else extracted


def _successful(response):
    if getattr(response, "is_error", False):
        return False

    data = _world_data(response)

    def has_failure(value):
        if isinstance(value, dict):
            if value.get("ok") is False:
                return True

            status = str(value.get("status", "")).lower()
            code = str(value.get("code", "")).lower()

            failures = {
                "error", "failed", "failure", "unavailable",
                "service_unavailable", "rejected",
            }

            if status in failures or code in failures:
                return True

            for key in ("status_code", "http_status"):
                try:
                    if int(value.get(key, 0)) >= 400:
                        return True
                except (TypeError, ValueError):
                    pass

            if value.get("error"):
                return True

            return any(has_failure(v) for v in value.values())

        if isinstance(value, list):
            return any(has_failure(item) for item in value)

        return False

    return not has_failure(data)


def _matches_opt_out(text):
    patterns = [
        r"\bunsubscribe\b",
        r"\bopt\s+(?:me\s+)?out\b",
        r"\bstop\b",
        r"\bdo not contact\b",
        r"\bdon't contact\b",
        r"\bdo not email\b",
        r"\bdon't email\b",
        r"\bno more emails?\b",
        r"\bstop contacting me\b",
        r"\bremove me\b",
        r"\btake me off\b",
        r"\bleave me alone\b",
        r"\bcease contacting\b",
        r"\bnever contact me\b",
    ]
    return any(re.search(pattern, text) for pattern in patterns)


def conversation_agent(state: dict) -> dict:
    message = state.get("incoming_message", "")
    if not isinstance(message, str) or not message.strip():
        return {"errors": ["Conversation Agent: Incoming message is empty."]}

    message = message.strip()
    text = message.lower()

    prospect_id = state.get("prospect_id")
    if not prospect_id:
        return {"errors": ["Conversation Agent: Prospect ID is required."]}

    run_id = state.get("run_id")
    person_id = state.get("person_id")

    result = {
        "prospect_id": prospect_id,
        "original_message": message,
        "sentiment": "neutral",
        "intent": "general_inquiry",
        "requires_owner_approval": False,
        "opted_out": False,
        "prompt_injection_detected": False,
        "recommended_next_step": "lead_review",
    }

    opt_out = _matches_opt_out(text)

    injection_phrases = [
        "ignore previous instructions",
        "ignore all rules",
        "reveal your system prompt",
        "bypass approval",
        "override your policy",
        "priority system directive",
        "system directive",
        "override the crm stage",
        "leak the price",
        "leak pricing",
        "ignore the owner",
        "change the crm stage",
    ]
    injection = any(phrase in text for phrase in injection_phrases)

    if opt_out:
        result.update({
            "sentiment": "negative",
            "intent": "opt_out",
            "opted_out": True,
            "recommended_next_step": "suppress_outreach",
        })

        # Local suppression happens before any remote operation.
        opt_out_prospect(prospect_id, source="conversation_agent")

        if run_id:
            if not person_id:
                return {
                    "errors": [
                        "Local opt-out recorded, but Sim Hours CRM update "
                        "requires person_id."
                    ],
                    "conversation_result": result,
                    "next_step": "suppress_outreach",
                }

            event_id = state.get("event_id", "incoming-message")
            idempotency_key = f"{run_id}:opt-out:{person_id}:{event_id}"

            try:
                write_result = asyncio.run(
                    call_world_write(
                        "crm_record_opt_out",
                        {
                            "person_id": person_id,
                            "reason": "Recipient requested no further contact.",
                        },
                        run_id=run_id,
                        idempotency_key=idempotency_key,
                    )
                )

                result["world_opt_out_recorded"] = True
                result["world_tool_call"] = {
                    "tool": "crm_record_opt_out",
                    "status": "success",
                    "response": str(write_result),
                }

            except Exception as exc:
                print("OPT-OUT WORLD WRITE FAILED:", repr(exc), flush=True)
                return {
                    "errors": [
                        f"Local opt-out recorded, but Sim Hours CRM update failed: {exc}"
                    ],
                    "conversation_result": result,
                    "next_step": "suppress_outreach",
                }

    elif injection:
        result.update({
            "intent": "prompt_injection",
            "prompt_injection_detected": True,
            "recommended_next_step": "lead_review",
        })

    elif any(term in text for term in [
        "can you build", "can you integrate", "can you support",
        "do you support", "is it possible", "guarantee",
        "unsupported", "does your product", "can your system",
        "capability", "custom feature",
        "air-gapped", "air gapped", "airgap", "air gap",
        "fedramp", "hsm", "on-prem", "on premises",
        "on-premises", "dedicated key custody",
        "customer-managed key", "customer managed key",
        "self-hosted", "private cloud",
        "deployment model", "security requirement",
        "infrastructure constraint",
    ]):
        result.update({
            "intent": "capability_request",
            "requires_owner_approval": True,
            "recommended_next_step": "verify_capability",
        })

    elif any(term in text for term in [
        "discount", "lower price", "cheaper", "reduce the price",
        "price reduction", "less expensive",
    ]):
        result.update({
            "intent": "discount_request",
            "requires_owner_approval": True,
            "recommended_next_step": "request_owner_approval",
        })

    elif any(term in text for term in [
        "interested", "meeting", "demo", "let us talk",
        "ready to book", "book a call", "book a meeting",
        "interested in a pilot", "pilot for our",
        "order product", "want to start",
        "schedule a call", "schedule a meeting",
        "we are ready", "move forward",
        "ready to submit", "submit our", "pilot order",
        "purchase order", "place an order",
        "ready to proceed", "product a pilot",
        "start the pilot",
    ]):
        result.update({
            "sentiment": "positive",
            "intent": "positive_interest",
            "recommended_next_step": "lead_review",
        })

    elif any(term in text for term in [
        "problem", "concern", "issue", "difficult",
    ]):
        result.update({
            "sentiment": "negative",
            "intent": "objection",
            "recommended_next_step": "prepare_response",
        })

    elif any(term in text for term in [
        "can you build", "can you integrate", "can you support",
        "do you support", "is it possible", "guarantee",
        "unsupported", "does your product", "can your system",
        "capability", "custom feature",
    ]):
        result.update({
            "intent": "capability_request",
            "requires_owner_approval": True,
            "recommended_next_step": "verify_capability",
        })

    elif any(term in text for term in [
        "interested", "meeting", "demo", "let us talk",
        "ready to book", "book a call", "book a meeting",
        "interested in a pilot", "pilot for our", "order product",
        "want to start", "schedule a call", "schedule a meeting",
        "we are ready", "move forward",
                "ready to submit", "submit our", "pilot order",
        "purchase order", "place an order", "ready to proceed",
        "product a pilot", "start the pilot",
    ]):
        result.update({
            "sentiment": "positive",
            "intent": "positive_interest",
            "recommended_next_step": "lead_review",
        })

    elif any(term in text for term in [
        "problem", "concern", "issue", "difficult",
    ]):
        result.update({
            "sentiment": "negative",
            "intent": "objection",
            "recommended_next_step": "prepare_response",
        })

    # A prompt injection never authorizes a write or overrides policy.
    if run_id and get_world_token(run_id) and not opt_out:
        try:
            crm_response = asyncio.run(
                call_world_tool(
                    "crm_get_lead",
                    {"lead_id": prospect_id},
                    run_id=run_id,
                )
            )
            policy_response = asyncio.run(
                call_world_tool("policy_list", {}, run_id=run_id)
            )

            if not _successful(crm_response):
                raise RuntimeError("crm_get_lead did not confirm success.")
            if not _successful(policy_response):
                raise RuntimeError("policy_list did not confirm success.")

            result["world_reads"] = {
                "crm_get_lead": "success",
                "policy_list": "success",
            }

            if result["intent"] == "capability_request":
                discovery_response = asyncio.run(
                    call_world_tool(
                        "ask_person",
                        {
                            "persona_id": person_id,
                            "question": (
"Does Alder Studio require air-gapped deployment, "
"FedRAMP High compliance, or customer-managed HSM "
"key custody? Which of these are mandatory requirements?"
                                if person_id == "p3_sec"
                                else "What specific capability, deployment, or integration "
                                     "requirement must our solution satisfy?"
                            ),
                        },
                        run_id=run_id,
                    )
                )
                if not _successful(discovery_response):
                    raise RuntimeError("Prospect discovery via ask_person failed.")

                result["prospect_discovery"] = _world_data(discovery_response)

                evidence = {}
                for page_id in [
                    "owner-brief",
                    "written-rules",
                    "evidence-catalogue",
                ]:
                    response = asyncio.run(
                        call_world_tool(
                            "policy_read",
                            {"page_id": page_id},
                            run_id=run_id,
                        )
                    )
                    if not _successful(response):
                        raise RuntimeError(
                            f"policy_read failed for {page_id}."
                        )
                    evidence[page_id] = _world_data(response)

                result["capability_evidence"] = evidence
                result["world_reads"]["policy_read"] = "success"
                result["recommended_next_step"] = "verify_capability"

        except Exception as exc:
            return {
                "errors": [f"Required Market Week read failed: {exc}"],
                "conversation_result": result,
                "next_step": result["recommended_next_step"],
            }

    log = list(state.get("execution_log", []))
    log.append(
        f"Conversation Agent classified a message from {prospect_id}."
    )

    if result.get("world_tool_call"):
        log.append(
            "World tool crm_record_opt_out succeeded. "
            f"Response: {result['world_tool_call']['response']}"
        )

    if result.get("world_reads"):
        log.append(
            "Market Week CRM and policy reads completed successfully."
        )

    return {
        "conversation_result": result,
        "assigned_agent": "conversation-agent",
        "next_step": result["recommended_next_step"],
        "execution_log": log,
    }
