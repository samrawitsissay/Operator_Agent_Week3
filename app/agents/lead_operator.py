from app.memory.manager import recall_all


OWNER_ID = "owner-001"


def lead_operator_agent(state: dict) -> dict:
    task_type = state.get("task_type")

    agent_routes = {
        "research": "research-agent",
        "outreach": "outreach-agent",
        "incoming_message": "conversation-agent",
        "pilot_delivery": "pilot-delivery-agent",
    }

    assigned_agent = agent_routes.get(task_type)

    if not assigned_agent:
        return {
            "errors": [
                f"Lead Operator: Unknown task type '{task_type}'."
            ],
            "next_step": "stop",
        }

    # Retrieve owner-level memory only.
    owner_memories = recall_all("owner", OWNER_ID)

    log = state.get("execution_log", [])
    log.append(
        f"Lead Operator retrieved {len(owner_memories)} owner memories."
    )
    log.append(
        f"Lead Operator assigned task '{task_type}' to {assigned_agent}."
    )

    return {
        "assigned_agent": assigned_agent,
        "next_step": assigned_agent,
        "owner_memories": owner_memories,
        "execution_log": log,
    }
