import asyncio
import json
import os

import httpx
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():
    load_dotenv()

    url = os.getenv("SIMHOURS_RELAY_URL")
    key = os.getenv("SIMHOURS_RELAY_KEY")

    if not url or not key:
        raise RuntimeError("Relay URL or key is missing from .env")

    headers = {"Authorization": f"Bearer {key}"}

    print("Connecting to Sim Hours relay...")

    async with httpx.AsyncClient(headers=headers, timeout=30.0) as client:
        async with streamable_http_client(
            url,
            http_client=client,
        ) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                result = await session.initialize()
                print("MCP initialization successful.")
                print("Server:", result.server_info.name)
                print("Version:", result.server_info.version)
                response = await session.list_tools()

                print("\nAvailable relay tools:")
                for tool in response.tools:
                    print("\nTool:", tool.name)
                    print("Description:", tool.description or "No description")
                    print("Input schema:")
                    print(json.dumps(tool.input_schema, indent=2))

if __name__ == "__main__":
    asyncio.run(main())
