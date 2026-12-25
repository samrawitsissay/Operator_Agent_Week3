from urllib.parse import urlparse

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
import mcp.client.streamable_http as mcp_http


def validate_mcp_url(mcp_url):
    if not isinstance(mcp_url, str) or not mcp_url.strip():
        raise ValueError("World MCP URL is required.")

    parsed = urlparse(mcp_url)

    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Invalid world MCP URL.")

    if parsed.username or parsed.password or parsed.fragment:
        raise ValueError("World MCP URL contains unsupported components.")

    local_hosts = {"localhost", "127.0.0.1", "::1"}

    if parsed.scheme == "http" and parsed.hostname not in local_hosts:
        raise ValueError("Remote world MCP endpoints must use HTTPS.")

    return mcp_url


async def verify_world_connection(mcp_url, operator_token):
    validate_mcp_url(mcp_url)

    if not isinstance(operator_token, str) or not operator_token.strip():
        raise ValueError("World operator token is required.")

    async with mcp_http.httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {operator_token}"},
        timeout=10.0,
    ) as http_client:
        async with streamable_http_client(
            mcp_url,
            http_client=http_client,
        ) as (read_stream, write_stream):
            async with ClientSession(
                read_stream, write_stream
            ) as session:
                await session.initialize()
                result = await session.list_tools()
                return [tool.name for tool in result.tools]
