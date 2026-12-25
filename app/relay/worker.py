import asyncio
import json
import os

import httpx
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


LOCAL_URL = "http://127.0.0.1:8000/mcp"
ALLOWED_TOOLS = {
    "describe",
    "status",
    "start_session",
    "deliver",
    "stop",
}


def unpack(result):
    data = getattr(result, "structured_content", None)

    if isinstance(data, dict):
        return data

    for item in getattr(result, "content", []):
        if getattr(item, "text", None):
            try:
                return json.loads(item.text)
            except json.JSONDecodeError:
                pass

    return {}


async def reply(relay, message_id, output=None, error=None):
    args = {"message_id": message_id}

    if error:
        args["error"] = error
    else:
        args["output"] = output or {}

    result = await relay.call_tool("endpoint_reply", args)

    if result.is_error:
        print(f"Reply failed for {message_id}")
    else:
        print(f"Reply sent for {message_id}")


async def process_message(item, relay, local, local_schemas):
    message_id = item.get("message_id")
    run_id = item.get("run_id")
    kind = item.get("kind")

    if not message_id:
        print("Inbox item has no message_id. Skipping.")
        return

    # Acknowledge before processing to prevent redelivery.
    ack = await relay.call_tool(
        "endpoint_inbox_ack",
        {"message_id": message_id},
    )

    if ack.is_error:
        print(f"Acknowledgement failed: {message_id}")
        return

    try:
        if kind == "probe":
            await reply(
                relay,
                message_id,
                output={
                    "status": "ok",
                    "body": {"status": "healthy"},
                },
            )
            return

        if kind == "webhook":
            webhook_id = item.get("webhook_id")
            event_type = item.get("type")
            body = item.get("body") or {}

            if not run_id or not webhook_id or not event_type:
                raise ValueError("Incomplete webhook envelope.")

            if not isinstance(body, dict):
                raise ValueError("Webhook body must be an object.")

            virtual_now = body.get("virtual_now")
            payload = body.get("payload", body)

            if not virtual_now:
                raise ValueError("Webhook is missing virtual_now.")

            result = await local.call_tool(
                "deliver",
                {
                    "run_id": run_id,
                    "event_id": webhook_id,
                    "kind": event_type,
                    "virtual_now": virtual_now,
                    "payload": payload,
                },
            )

            if result.is_error:
                raise RuntimeError("Local webhook delivery failed.")

            await reply(relay, message_id, output=unpack(result))
            return

        if kind not in ("call", "health"):
            raise ValueError("Unsupported inbox message kind.")

        tool_name = item.get("tool")
        args = item.get("args") or {}

        if tool_name not in ALLOWED_TOOLS:
            raise ValueError("Tool is not allowed.")

        if not isinstance(args, dict):
            raise ValueError("Tool arguments must be an object.")

        args = dict(args)

        if tool_name in ("deliver", "stop"):
            if not run_id:
                raise ValueError("Missing envelope run_id.")

            if "run_id" in args and args["run_id"] != run_id:
                raise ValueError("Envelope run_id does not match tool run_id.")

            args["run_id"] = run_id

        required = local_schemas[tool_name].get("required", [])

        if "run_id" in required:
            if not run_id:
                raise ValueError("Missing envelope run_id.")
            if "run_id" in args and args["run_id"] != run_id:
                raise ValueError("Run ID mismatch.")
            args["run_id"] = run_id

        missing = [
            field for field in required
            if field not in args
        ]

        if missing:
            raise ValueError(
                f"Missing required arguments: {', '.join(missing)}"
            )

        result = await local.call_tool(tool_name, args)

        if result.is_error:
            raise RuntimeError(f"Local tool {tool_name} failed.")

        await reply(relay, message_id, output=unpack(result))

    except ValueError as exc:
        await reply(
            relay,
            message_id,
            error={
                "code": "invalid_message",
                "message": str(exc)[:500],
            },
        )

    except Exception as exc:
        print(f"Processing error: {type(exc).__name__}: {exc}")
        await reply(
            relay,
            message_id,
            error={
                "code": "tool_failed",
                "message": "The requested operation could not be completed.",
            },
        )


async def main():
    load_dotenv()

    relay_url = os.getenv("SIMHOURS_RELAY_URL")
    relay_key = os.getenv("SIMHOURS_RELAY_KEY")

    if not relay_url or not relay_key:
        raise RuntimeError("Relay URL or key is missing from .env")

    headers = {"Authorization": f"Bearer {relay_key}"}

    print("Connecting to local Operator Agent...")
    async with streamable_http_client(LOCAL_URL) as (local_read, local_write):
        async with ClientSession(local_read, local_write) as local:
            await local.initialize()

            local_result = await local.list_tools()
            local_schemas = {
                tool.name: tool.input_schema
                for tool in local_result.tools
            }

            missing = ALLOWED_TOOLS - set(local_schemas)
            if missing:
                raise RuntimeError(f"Missing local tools: {sorted(missing)}")

            print("Local Operator Agent connected.")

            async with httpx.AsyncClient(
                headers=headers,
                timeout=35.0,
            ) as client:
                async with streamable_http_client(
                    relay_url,
                    http_client=client,
                ) as (relay_read, relay_write):
                    async with ClientSession(
                        relay_read, relay_write
                    ) as relay:
                        await relay.initialize()
                        print("Sim Hours Relay connected.")
                        print("Relay worker is listening. Press Ctrl+C to stop.")

                        while True:
                            try:
                                result = await relay.call_tool(
                                    "endpoint_inbox_next",
                                    {"wait_s": 20},
                                )

                                if result.is_error:
                                    print("Inbox request failed. Retrying...")
                                    await asyncio.sleep(3)
                                    continue

                                item = unpack(result)

                                if not item or not item.get("message_id"):
                                    continue

                                print(
                                    "Received:",
                                    item.get("kind"),
                                    item.get("message_id"),
                                )

                                await process_message(
                                    item,
                                    relay,
                                    local,
                                    local_schemas,
                                )

                            except asyncio.CancelledError:
                                raise
                            except Exception as exc:
                                print(
                                    f"Inbox loop error: "
                                    f"{type(exc).__name__}: {exc}"
                                )
                                await asyncio.sleep(3)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nRelay worker stopped.")
