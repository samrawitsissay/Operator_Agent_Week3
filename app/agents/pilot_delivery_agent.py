
def pilot_delivery_agent(state: dict) -> dict:
    """
    Evaluate whether a pilot delivery request is sufficiently documented.

    This agent does not submit orders or execute Factory actions.
    """

    request = state.get("pilot_delivery_request", {})

    if not isinstance(request, dict) or not request:
        return {
            "delivery_result": {
                "status": "blocked",
                "reason": "Pilot delivery request is missing."
            },
            "assigned_agent": "pilot-delivery-agent",
            "next_step": "stop",
            "errors": ["Pilot Delivery Agent: Request is missing."]
        }

    order_id = request.get("order_id")
    specification = request.get("product_specification")
    unresolved = request.get("unresolved_requirements", [])
    defaults = request.get("documented_defaults", [])

    if not order_id or not isinstance(specification, dict) or not specification:
        return {
            "delivery_result": {
                "status": "blocked",
                "reason": "Order ID and product specification are required."
            },
            "assigned_agent": "pilot-delivery-agent",
            "next_step": "stop",
            "errors": ["Pilot Delivery Agent: Required order information is missing."]
        }

    if not isinstance(unresolved, list) or not isinstance(defaults, list):
        return {
            "delivery_result": {
                "status": "blocked",
                "reason": "Requirements and defaults must be lists."
            },
            "assigned_agent": "pilot-delivery-agent",
            "next_step": "stop",
            "errors": ["Pilot Delivery Agent: Invalid requirements format."]
        }

    valid_defaults = {
        item.get("requirement")
        for item in defaults
        if isinstance(item, dict)
        and item.get("type") == "conservative_operational_default"
        and item.get("decision")
        and item.get("source")
        and item.get("requirement")
    }

    uncovered = [
        requirement
        for requirement in unresolved
        if requirement not in valid_defaults
    ]

    if uncovered:
        result = {
            "status": "blocked",
            "order_id": order_id,
            "uncovered_requirements": uncovered,
            "reason": "Some requirements lack documented conservative defaults."
        }
        next_step = "stop"
        errors = ["Pilot Delivery Agent: Discovery is incomplete."]
    else:
        result = {
            "status": "discovery_ready",
            "order_id": order_id,
            "uncovered_requirements": [],
            "reason": (
                "Discovery passed. Owner approval, budget verification, "
                "and Factory contract validation are still required."
            ),
            "execution_authorized": False
        }
        next_step = "stop"
        errors = []

    log = state.get("execution_log", [])
    log.append(
        f"Pilot Delivery Agent evaluated order {order_id}: {result['status']}."
    )

    return {
        "delivery_result": result,
        "assigned_agent": "pilot-delivery-agent",
        "next_step": next_step,
        "execution_log": log,
        "errors": errors
    }
