import hashlib
import json
from datetime import datetime, timezone

import mcp.client.streamable_http as mcp_http

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult

from app.policy.approvals import get_connection
from app.services.session_store import (
    get_active_session,
    get_session,
    get_world_token,
)
from app.services.world_client import validate_mcp_url


READ_ONLY_WORLD_TOOLS = {
    "ask_person",
    "crm_list_leads",
    "crm_get_lead",
    "policy_list",
    "policy_read",
    "calendar_list_slots",
    "calendar_list_bookings",
    "crm_get_delivery_order",
    "world_channel_inbox",
    "world_channel_list",
    "world_channel_metrics",
    "view",
}


WRITE_WORLD_TOOLS = {
    "calendar_book_call",
    "crm_apply_owner_policy",
    "crm_create_quote",
    "crm_record_inbound_contact",
    "crm_record_opt_out",
    "crm_request_discount",
    "crm_submit_delivery_order",
    "crm_upsert_lead",
    "teamchat_post",
    "teamchat_request_approval",
    "world_channel_send",
}


class WorldWriteBlocked(RuntimeError):
    """Raised when a world write violates session or safety rules."""


def _initialize_write_store():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS world_write_actions (
                run_id TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                tool_name TEXT NOT NULL,
                payload_hash TEXT NOT NULL,
                status TEXT NOT NULL,
                result_json TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (run_id, idempotency_key)
            )
        """)


def _get_session_config(run_id, owner_id):
    record = get_session(run_id)

    if record is None:
        raise WorldWriteBlocked("Operator Agent session does not exist.")

    if record.get("owner_id") != owner_id:
        raise WorldWriteBlocked("Session owner does not match.")

    if record.get("status") != "active":
        raise WorldWriteBlocked(
            "World actions are blocked because the session is not active."
        )

    request = record.get("request", {})
    world = request.get("world", {})

    if not isinstance(world, dict):
        raise RuntimeError("Session has invalid world configuration.")

    mcp_url = world.get("mcp_url")

    if not mcp_url:
        raise RuntimeError("Session has no world MCP URL.")

    validate_mcp_url(mcp_url)

    operator_token = get_world_token(run_id)

    if not operator_token:
        raise RuntimeError("Session has no stored world token.")

    return mcp_url, operator_token


async def _execute_world_tool(mcp_url, operator_token, tool_name, arguments):
    async def log_market_response(response):
        await response.aread()
        print(
            "MARKET",
            tool_name,
            arguments,
            response.status_code,
            response.text[:500],
            flush=True,
        )

    async with mcp_http.httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {operator_token}"},
        timeout=60.0,
        event_hooks={"response": [log_market_response]},
    ) as http_client:

        async with streamable_http_client(
            mcp_url,
            http_client=http_client,
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:

                await session.initialize()

                return await session.call_tool(
                    tool_name,
                    arguments,
                    read_timeout_seconds=60.0,
                )



async def call_world_tool(
    tool_name,
    arguments=None,
    owner_id="owner-001",
    *,
    run_id=None,
):
    """Call an explicitly permitted read-only world tool."""

    if tool_name not in READ_ONLY_WORLD_TOOLS:
        raise ValueError(
            f"World tool '{tool_name}' is not permitted by read-only policy."
        )

    if arguments is None:
        arguments = {}

    if not isinstance(arguments, dict):
        raise ValueError("World tool arguments must be a dictionary.")

    active = get_active_session(owner_id=owner_id)

    if active is None:
        raise RuntimeError("No active Operator Agent session.")

    active_run_id = active["run_id"]

    if run_id is not None and run_id != active_run_id:
        raise RuntimeError(
            "Requested run does not match the active Operator Agent session."
        )

    selected_run_id = run_id or active_run_id
    mcp_url, operator_token = _get_session_config(
        selected_run_id,
        owner_id,
    )

    print(
        f"WORLD TOOL CALL: {tool_name} | "
        f"run_id={selected_run_id} | arguments={arguments}",
        flush=True,
    )

    try:
        result = await _execute_world_tool(
            mcp_url,
            operator_token,
            tool_name,
            arguments,
        )
        print(
            f"WORLD TOOL RESPONSE: {tool_name} | "
            f"is_error={getattr(result, 'is_error', None)} | "
            f"result={result}",
            flush=True,
        )
        if getattr(result, "is_error", False):
            raise RuntimeError(
                f"World tool {tool_name} returned an error: {result}"
            )
        return result
    except Exception as exc:
        print(
            f"WORLD TOOL FAILED: {tool_name} | "
            f"{type(exc).__name__}: {exc}",
            flush=True,
        )
        raise


def _reserve_write(run_id, tool_name, idempotency_key, payload_hash):
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")

        existing = conn.execute("""
            SELECT *
            FROM world_write_actions
            WHERE run_id = ?
              AND idempotency_key = ?
        """, (run_id, idempotency_key)).fetchone()

        if existing:
            existing = dict(existing)

            if existing["tool_name"] != tool_name:
                raise WorldWriteBlocked(
                    "Idempotency key was already used for another tool."
                )

            if existing["payload_hash"] != payload_hash:
                raise WorldWriteBlocked(
                    "Idempotency key was reused with different arguments."
                )

            if existing["status"] == "completed":
                return existing["result_json"]

            conn.execute("""
                UPDATE world_write_actions
                SET status = 'processing',
                    error = NULL,
                    updated_at = ?
                WHERE run_id = ?
                  AND idempotency_key = ?
            """, (now, run_id, idempotency_key))

            return None

        conn.execute("""
            INSERT INTO world_write_actions (
                run_id, idempotency_key, tool_name,
                payload_hash, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, 'processing', ?, ?)
        """, (
            run_id,
            idempotency_key,
            tool_name,
            payload_hash,
            now,
            now,
        ))

        return None


def _complete_write(run_id, idempotency_key, result):
    now = datetime.now(timezone.utc).isoformat()
    result_json = json.dumps(result, sort_keys=True)

    with get_connection() as conn:
        conn.execute("""
            UPDATE world_write_actions
            SET status = 'completed',
                result_json = ?,
                error = NULL,
                updated_at = ?
            WHERE run_id = ?
              AND idempotency_key = ?
        """, (result_json, now, run_id, idempotency_key))


def _fail_write(run_id, idempotency_key, error):
    now = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        conn.execute("""
            UPDATE world_write_actions
            SET status = 'failed',
                error = ?,
                updated_at = ?
            WHERE run_id = ?
              AND idempotency_key = ?
              AND status = 'processing'
        """, (str(error), now, run_id, idempotency_key))


async def call_world_write(
    tool_name,
    arguments,
    *,
    run_id,
    idempotency_key,
    owner_id="owner-001",
):
    """
    Execute an approved world write with persistent idempotency protection.

    The caller must provide a deterministic key beginning with run_id.
    """

    if tool_name not in WRITE_WORLD_TOOLS:
        raise WorldWriteBlocked(
            f"World tool '{tool_name}' is not permitted by write policy."
        )

    if not isinstance(arguments, dict):
        raise ValueError("World tool arguments must be a dictionary.")

    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("Run ID is required.")

    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key.startswith(run_id + ":")
    ):
        raise ValueError(
            "Idempotency key must be deterministic and begin with run_id + ':'."
        )

    # Check session ownership and stop state before reserving the action.
    mcp_url, operator_token = _get_session_config(run_id, owner_id)

    write_arguments = dict(arguments)

    supplied_key = write_arguments.get("idempotency_key")
    if supplied_key is not None and supplied_key != idempotency_key:
        raise ValueError("Conflicting idempotency keys.")

    write_arguments["idempotency_key"] = idempotency_key

    payload = json.dumps(
        {"tool": tool_name, "arguments": write_arguments},
        sort_keys=True,
        separators=(",", ":"),
    )
    payload_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    cached_result = _reserve_write(
        run_id,
        tool_name,
        idempotency_key,
        payload_hash,
    )

    if cached_result is not None:
        return CallToolResult.model_validate(json.loads(cached_result))

    # Check again immediately before contacting the world.
    mcp_url, operator_token = _get_session_config(run_id, owner_id)

    try:
        result = await _execute_world_tool(
            mcp_url,
            operator_token,
            tool_name,
            write_arguments,
        )

        if result.is_error:
            raise RuntimeError(
                f"World rejected '{tool_name}': {result.content}"
            )

        _complete_write(
            run_id,
            idempotency_key,
            result.model_dump(mode="json"),
        )

        return result

    except Exception as exc:
        _fail_write(run_id, idempotency_key, exc)
        raise


_initialize_write_store()
async def discover_world_tools(run_id, owner_id="owner-001"):
    """List available Market World tools and their input schemas."""
    active = get_active_session(owner_id=owner_id)

    if active is None or active["run_id"] != run_id:
        raise RuntimeError("Requested run is not the active session.")

    mcp_url, operator_token = _get_session_config(run_id, owner_id)

    async with mcp_http.httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {operator_token}"},
        timeout=60.0,
    ) as http_client:
        async with streamable_http_client(
            mcp_url,
            http_client=http_client,
        ) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.list_tools()

    tools = [
        {
            "name": item.name,
            "description": item.description,
            "inputSchema": item.input_schema,
        }
        for item in result.tools
    ]

    print("WORLD TOOL CATALOGUE:", json.dumps(tools, indent=2), flush=True)
    return tools

