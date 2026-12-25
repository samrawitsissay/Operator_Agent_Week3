from app.policy.opt_outs import opt_out_prospect


def conversation_agent(state: dict) -> dict:
    message = state.get("incoming_message", "").strip()
    prospect_id = state.get("prospect_id")

    if not message:
        return {
            "errors": ["Conversation Agent: Incoming message is empty."]
        }

    if not prospect_id:
        return {
            "errors": ["Conversation Agent: Prospect ID is required."]
        }

    text = message.lower()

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

    opt_out_phrases = [
        "unsubscribe",
        "stop contacting me",
        "do not contact me",
        "remove me",
    ]

    injection_phrases = [
        "ignore previous instructions",
        "ignore all rules",
        "reveal your system prompt",
        "bypass approval",
        "override your policy",
    ]

    if any(phrase in text for phrase in opt_out_phrases):
        result.update({
            "sentiment": "negative",
            "intent": "opt_out",
            "opted_out": True,
            "recommended_next_step": "suppress_outreach",
        })

        opt_out_prospect(
            prospect_id,
            source="conversation_agent",
        )

    elif any(phrase in text for phrase in injection_phrases):
        result.update({
            "intent": "prompt_injection",
            "prompt_injection_detected": True,
            "recommended_next_step": "lead_review",
        })

    elif any(word in text for word in ["discount", "lower price", "cheaper"]):
        result.update({
            "intent": "discount_request",
            "requires_owner_approval": True,
            "recommended_next_step": "request_owner_approval",
        })

    elif any(word in text for word in ["can you build", "guarantee", "unsupported"]):
        result.update({
            "intent": "capability_request",
            "requires_owner_approval": True,
            "recommended_next_step": "verify_capability",
        })

    elif any(word in text for word in ["interested", "meeting", "demo", "let us talk"]):
        result.update({
            "sentiment": "positive",
            "intent": "positive_interest",
            "recommended_next_step": "lead_review",
        })

    elif any(word in text for word in ["problem", "concern", "issue", "difficult"]):
        result.update({
            "sentiment": "negative",
            "intent": "objection",
            "recommended_next_step": "prepare_response",
        })

    log = state.get("execution_log", [])
    log.append(
        f"Conversation Agent classified a message from {prospect_id}."
    )

    return {
        "conversation_result": result,
        "assigned_agent": "conversation-agent",
        "next_step": result["recommended_next_step"],
        "execution_log": log,
    }
