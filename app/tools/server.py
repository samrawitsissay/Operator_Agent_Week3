from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from app.policy.approvals import get_connection

from app.services.session_store import create_session, get_session, stop_session
from app.services.delivery import deliver_event
from app.services.world_client import validate_mcp_url
from app.services.session_validation import (
    parse_utc_datetime,
    validate_world_expiry,
)



BASE_DIR = Path(__file__).resolve().parents[2]
AGENTS_FILE = BASE_DIR / "registries" / "agents.json"
PRODUCTS_FILE = BASE_DIR / "registries" / "products.json"


server = MCPServer(
    name="Operator Agent",
    version="1.0.0",
    instructions="Operator Contract v1 MCP server.",
)


def load_registry(path: Path, key: str) -> list:
    if not path.exists():
        raise FileNotFoundError(f"Registry file not found: {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    records = data.get(key)

    if not isinstance(records, list):
        raise ValueError(f"Invalid registry structure: {path}")

    return records


@server.tool(
    name="describe",
    description="Returns the Operator Agent contract, registered agents, and products.",
    structured_output=True,
)
def describe() -> dict[str, str]:
    return {
        "contract": "operator",
        "contract_version": "1",
        "name": "Operator Agent",
        "version": "1.0.0",
    }
@server.tool(
    name="status",
    description="Returns the current state of the Operator Agent.",
    structured_output=True,
)
def status() -> dict:
    cutoff = (
        datetime.now(timezone.utc) - timedelta(minutes=5)
    ).isoformat()

    with get_connection() as conn:
        active_session = conn.execute("""
            SELECT run_id
            FROM operator_sessions
            WHERE status = 'active'
            ORDER BY created_at DESC
            LIMIT 1
        """).fetchone()

        latest_session = conn.execute("""
            SELECT run_id, status
            FROM operator_sessions
            ORDER BY updated_at DESC
            LIMIT 1
        """).fetchone()

        processing_events = conn.execute("""
            SELECT event_id
            FROM processed_events
            WHERE status = 'processing'
              AND updated_at >= ?
            ORDER BY created_at
        """, (cutoff,)).fetchall()

    in_flight = [row["event_id"] for row in processing_events]

    if in_flight:
        current_state = "working"
    elif active_session:
        current_state = "idle"
    elif latest_session and latest_session["status"] == "stopped":
        current_state = "stopped"
    else:
        current_state = "idle"

    return {
        "state": current_state,
    }



@server.tool(
    name="start_session",
    description="Validates and starts an Operator Agent session.",
    structured_output=True,
)
async def start_session(
    run_id: str,
    client_name: str,
    brief: str,
    goal: dict,
    world: dict,
    virtual_now: str,
    owner_brief_id: str | None = None,
    products: list | None = None,
    deadline_at: str | None = None,
) -> dict:
    if not isinstance(run_id, str) or not run_id.strip():
        return {"accepted": False, "message": "Run ID is required."}

    # A repeated run must return its original response without reconnecting.
    existing = get_session(run_id)
    if existing:
        original = existing["response"]
        return {
            "accepted": original["accepted"],
            "message": original.get("message", ""),
        }

    try:
        if not isinstance(client_name, str) or not client_name.strip():
            raise ValueError("Client name is required.")

        if not isinstance(brief, str) or not brief.strip():
            raise ValueError("Brief is required.")

        if not isinstance(goal, dict):
            raise ValueError("Goal must be an object.")

        if not isinstance(goal.get("text"), str) or not goal["text"].strip():
            raise ValueError("Goal text is required.")

        if not isinstance(goal.get("measure"), str) or not goal["measure"].strip():
            raise ValueError("Goal measure is required.")

        if not isinstance(world, dict):
            raise ValueError("World configuration is required.")

        mcp_url = world.get("mcp_url")
        operator_token = world.get("operator_token")
        expires_at = world.get("expires_at")

        print("SESSION INPUT DIAGNOSTICS:")
        print("World fields:", list(world.keys()))
        print("MCP URL present:", bool(mcp_url))
        print("Operator token present:", bool(operator_token))
        print("World expiry:", repr(expires_at))
        print("Virtual time:", repr(virtual_now))

        parse_utc_datetime(virtual_now, "virtual_now")

        if deadline_at is not None:
            parse_utc_datetime(deadline_at, "deadline_at")

        if products is not None and not isinstance(products, list):
            raise ValueError("Products must be a list.")

        # Contract checks may omit world credentials.
        # Real sessions must validate expiry and authenticate with the token.
        if operator_token:
            validate_world_expiry(expires_at)

            try:
                validate_mcp_url(mcp_url)
            except Exception as exc:
                print(
                    f"World URL validation failed: "
                    f"{type(exc).__name__}: {exc}"
                )
                return {
                    "accepted": False,
                    "message": "Invalid world MCP endpoint.",
                }
        else:
            print("No world token supplied; skipping world connection.")

        # Never persist the bearer token inside request_json.
        safe_world = {
            "mcp_url": mcp_url,
            "expires_at": expires_at,
        }

        request_data = {
            "run_id": run_id,
            "client_name": client_name,
            "brief": brief,
            "goal": goal,
            "world": safe_world,
            "virtual_now": virtual_now,
            "owner_brief_id": owner_brief_id,
            "products": products,
            "deadline_at": deadline_at,
        }

        response = create_session(
            run_id=run_id,
            owner_id="owner-001",
            client_name=client_name,
            request_data=request_data,
            world_token=operator_token,
        )

        return {
            "accepted": response["accepted"],
            "message": response.get("message", ""),
        }

    except (ValueError, TypeError, KeyError) as exc:
        print(
            f"Session validation failed: "
            f"{type(exc).__name__}: {exc}"
        )
        return {
            "accepted": False,
            "message": "Invalid session request or world token.",
        }

@server.tool(
    name="deliver",
    description="Processes an incoming event for the specified active Operator Agent session.",
    structured_output=True,
)
def deliver(
    run_id: str,
    event_id: str,
    kind: str,
    virtual_now: str,
    payload: dict,
) -> dict:
    print(
        "MCP DELIVER RECEIVED:",
        {
            "run_id": run_id,
            "event_id": event_id,
            "kind": kind,
            "payload_type": type(payload).__name__,
            "payload_keys": list(payload.keys()) if isinstance(payload, dict) else None,
            "payload": payload,
        },
        flush=True,
    )
    result = deliver_event(
        run_id=run_id,
        event_id=event_id,
        kind=kind,
        virtual_now=virtual_now,
        payload=payload,
    )

    return {
        "event_id": result["event_id"],
        "status": result["status"],
        "summary": result["summary"],
    }
@server.tool(
    name="stop",
    description="Stops the specified Operator Agent session.",
    structured_output=True,
)
def stop(
    run_id: str,
    stop_id: str,
    reason: str,
    virtual_now: str,
) -> dict:
    if not isinstance(run_id, str) or not run_id.strip():
        return {"stopped": False, "open_actions": 0}

    if not isinstance(stop_id, str) or not stop_id.strip():
        return {"stopped": False, "open_actions": 0}

    if not isinstance(reason, str) or not reason.strip():
        return {"stopped": False, "open_actions": 0}

    try:
        parse_utc_datetime(virtual_now, "virtual_now")
    except (ValueError, TypeError):
        return {"stopped": False, "open_actions": 0}

    try:
        return stop_session(
            run_id=run_id,
            stop_id=stop_id,
        )
    except ValueError:
        return {"stopped": False, "open_actions": 0}

if __name__ == "__main__":
    server.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8000,
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
    )






