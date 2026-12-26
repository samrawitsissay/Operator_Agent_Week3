from typing import TypedDict, Optional, Any


class OperatorState(TypedDict, total=False):
    pilot_delivery_request: dict[str, Any]
    session_id: str
    event_id: str
    run_id: str
    task: str
    task_type: str
    incoming_message: str

    prospect_id: Optional[str]
    person_id: Optional[str]
    prospect_data: dict[str, Any]

    research_result: dict[str, Any]
    qualification_result: dict[str, Any]
    qualification_status: str
    draft_message: str
    conversation_result: dict[str, Any]
    delivery_result: dict[str, Any]

    proposed_action: str
    approval_id: Optional[str]

    policy_allowed: bool
    policy_reason: str

    assigned_agent: str
    next_step: str

    errors: list[str]
    execution_log: list[str]
    owner_memories: list[dict[str, Any]]
