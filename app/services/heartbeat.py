from app.agents.graph import operator_graph
from app.services.scheduler import (
    claim_due_tasks,
    complete_scheduled_task,
    fail_scheduled_task,
)
from app.services.event_store import (
    claim_event,
    complete_event,
    fail_event,
    get_event_status,
)


def build_task_state(task):
    task_type = task["task_type"]
    payload = task["payload"]

    if not isinstance(payload, dict):
        raise ValueError("Scheduled task payload must be a dictionary.")

    state = {
        "task_type": task_type,
        "event_id": task["task_id"],
        "task": payload,
    }

    if task_type == "research":
        state["prospect_id"] = payload.get("prospect_id")
        state["prospect_data"] = payload.get("prospect_data", payload)

    elif task_type == "outreach":
        state["research_result"] = payload.get("research_result", {})

    elif task_type == "incoming_message":
        state["incoming_message"] = payload.get(
            "incoming_message", payload.get("message", "")
        )
        state["prospect_id"] = payload.get("prospect_id")

    elif task_type == "pilot_delivery":
        state["pilot_delivery_request"] = payload.get(
            "pilot_delivery_request", payload
        )

    else:
        raise ValueError(f"Unsupported scheduled task type: {task_type}")

    return state


def run_heartbeat(limit=10):
    tasks = claim_due_tasks(limit=limit)
    results = []

    for task in tasks:
        task_id = task["task_id"]
        event_claimed = False

        try:
            event_claimed = claim_event(
                event_id=task_id,
                event_type=f"scheduled:{task['task_type']}",
            )

            if not event_claimed:
                event = get_event_status(task_id)

                if event and event["status"] == "completed":
                    complete_scheduled_task(task_id)
                    results.append({
                        "task_id": task_id,
                        "status": "already_completed",
                    })
                else:
                    fail_scheduled_task(
                        task_id,
                        "Event already exists and is not completed. "
                        "Manual recovery is required.",
                    )
                    results.append({
                        "task_id": task_id,
                        "status": "blocked_duplicate_event",
                    })

                continue

            state = build_task_state(task)
            result = operator_graph.invoke(state)

            if result.get("errors"):
                raise RuntimeError("; ".join(result["errors"]))

            complete_event(task_id)
            complete_scheduled_task(task_id)

            results.append({
                "task_id": task_id,
                "status": "completed",
                "assigned_agent": result.get("assigned_agent"),
            })

        except Exception as exc:
            if event_claimed:
                fail_event(task_id, str(exc))

            fail_scheduled_task(task_id, str(exc))

            results.append({
                "task_id": task_id,
                "status": "failed",
                "error": str(exc),
            })

    return {
        "processed_count": len(results),
        "results": results,
    }
