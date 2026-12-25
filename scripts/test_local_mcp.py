import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


EXPECTED_TOOLS = {
    "describe",
    "status",
    "start_session",
    "deliver",
    "stop",
}


async def main():
    url = "http://127.0.0.1:8000/mcp"

    async with streamable_http_client(url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            result = await session.list_tools()
            registered = {tool.name for tool in result.tools}

            print("\nREGISTERED TOOLS:")
            for name in sorted(registered):
                print(f"- {name}")

            missing = EXPECTED_TOOLS - registered
            if missing:
                raise RuntimeError(f"Missing MCP tools: {sorted(missing)}")

            print("\nAll five expected tools are registered.")

            for tool_name in ("describe", "status"):
                print(f"\nTESTING: {tool_name}")
                response = await session.call_tool(tool_name, {})

                print("Is error:", response.is_error)
                print("Structured output:", response.structured_content)

                if response.is_error:
                    raise RuntimeError(f"{tool_name} failed")

    print("\nLOCAL MCP TEST PASSED")


if __name__ == "__main__":
    asyncio.run(main())
