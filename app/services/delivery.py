import hashlib
import json
from datetime import datetime
from app.services.session_store import get_active_session_for_run
from app.services.event_store import (
    claim_event,
    complete_event,
    fail_event,
    get_event_status,
)
from app.services.heartbeat import run_heartbeat
from app.agents.conversation_agent import conversation_agent


def _payload_hash(run_id, kind, virtual_now, payload):
    canonical = json.dumps(
        {
            "run_id": run_id,
            "kind": kind,
            "virtual_now": virtual_now,
            "payload": payload,
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _response(event_id, status, summary):
    return {
        "event_id": event_id,
        "status": status,
        "summary": summary[:2000],
    }


def deliver_event(run_id, event_id, kind, virtual_now, payload):
    if not isinstance(run_id, str) or not run_id.strip():
        return _response("", "ignored", "Run ID is required.")
    if not isinstance(event_id, str) or not event_id.strip():
        return _response("", "ignored", "Event ID is required.")

    if not isinstance(kind, str) or not kind.strip():
        return _response(event_id, "ignored", "Event kind is required.")

    if not isinstance(virtual_now, str) or not virtual_now.strip():
        return _response(event_id, "ignored", "Virtual time is required.")

    if not isinstance(payload, dict):
        return _response(event_id, "ignored", "Payload must be an object.")

    try:
        parsed_time = datetime.fromisoformat(
            virtual_now.replace("Z", "+00:00")
        )
        if parsed_time.tzinfo is None:
            raise ValueError("Timezone is required.")

        digest = _payload_hash(run_id, kind, virtual_now, payload)

    except (TypeError, ValueError):
        return _response(
            event_id,
            "ignored",
            "Virtual time or payload is invalid.",
        )

    existing = get_event_status(event_id)

    if existing is not None:
        if (
            existing["event_type"] != kind
            or existing["payload_hash"] != digest
        ):
            return _response(
                event_id,
                "ignored",
                "Event ID was already used with different event data.",
            )

        if existing["status"] == "completed":
            return existing["response"] or _response(
                event_id,
                "handled",
                "Event was already completed.",
            )

        return _response(
            event_id,
            "deferred",
            "Event was previously claimed but is not completed. Manual recovery is required.",
        )

    supported_kinds = {
        "tick",
        "mail.received",
        "approval.decided",
        "owner.changed",
        "call.updated",
        "delivery.updated",
    }

    if kind not in supported_kinds:
        return _response(event_id, "ignored", "Unsupported event kind.")

    session = get_active_session_for_run(
    run_id,
    owner_id="owner-001",
)

    if session is None:
        return _response(
            event_id,
            "deferred",
            "No active operator session was found.",
        )

    if kind in {"approval.decided", "owner.changed"}:
        return _response(
            event_id,
            "deferred",
            "This event requires a verified owner authorization mechanism.",
        )

    if kind in {"call.updated", "delivery.updated"}:
        return _response(
            event_id,
            "deferred",
            "This event type is recognized but its handler is not implemented.",
        )

    if not claim_event(
        event_id=event_id,
        event_type=kind,
        payload_hash=digest,
    ):
        existing = get_event_status(event_id)

        if existing is not None:
            if (
                existing["event_type"] != kind
                or existing["payload_hash"] != digest
            ):
                return _response(
                    event_id,
                    "ignored",
                    "Event ID was already used with different event data.",
                )

            if existing["status"] == "completed":
                return existing["response"] or _response(
                    event_id,
                    "handled",
                    "Event was already completed.",
                )

        return _response(
            event_id,
            "deferred",
            "Event could not be claimed. Manual recovery is required.",
        )

    try:
        if kind == "tick":
            result = run_heartbeat(
    limit=10,
    now=virtual_now,
    require_active_session=True,
)

            failed = sum(
                item["status"] in {"failed", "blocked_duplicate_event"}
                for item in result["results"]
            )

            if failed:
                response = _response(
                    event_id,
                    "deferred",
                    (
                        f"Heartbeat processed {result['processed_count']} tasks; "
                        f"{failed} task(s) failed or were blocked."
                    ),
                )
            else:
                response = _response(
                    event_id,
                    "handled",
                    f"Heartbeat processed {result['processed_count']} scheduled task(s).",
                )

        elif kind == "mail.received":
            message = payload.get(
                "message",
                payload.get("incoming_message"),
            )
            prospect_id = payload.get("prospect_id")

            if not isinstance(message, str) or not message.strip():
                response = _response(
                    event_id,
                    "deferred",
                    "Incoming message is missing or empty.",
                )

            elif not isinstance(prospect_id, str) or not prospect_id.strip():
                response = _response(
                    event_id,
                    "deferred",
                    "Prospect ID is missing or invalid.",
                )

            else:
                result = conversation_agent({
                    "incoming_message": message,
                    "prospect_id": prospect_id,
                    "event_id": event_id,
                })

                if result.get("errors"):
                    response = _response(
                        event_id,
                        "deferred",
                        "; ".join(result["errors"]),
                    )
                else:
                    conversation = result["conversation_result"]
                    response = _response(
                        event_id,
                        "handled",
                        (
                            f"Message classified as {conversation['intent']}. "
                            f"Recommended next step: {conversation['recommended_next_step']}."
                        ),
                    )

        else:
            response = _response(
                event_id,
                "ignored",
                "Event was not processed.",
            )

        complete_event(event_id, response)
        return response

    except Exception:
        fail_event(event_id, "Event processing failed.")
        return _response(
            event_id,
            "deferred",
            "Event processing failed. Manual recovery is required.",
        )
