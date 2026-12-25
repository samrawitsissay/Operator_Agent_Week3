from mcp.server.mcpserver import MCPServer


server = MCPServer(
    name="Operator Agent",
    version="1.0.0",
    instructions="Operator Contract v1 MCP server.",
)


@server.tool(
    name="describe",
    description="Returns the Operator Agent contract and capabilities.",
    structured_output=True,
)
def describe() -> dict:
    return {
        "contract": "operator",
        "contract_version": "1",
        "name": "Operator Agent",
        "version": "1.0.0",
        "capabilities": [
            "session_management",
            "event_delivery",
            "status_reporting",
            "owner_control",
        ],
    }


if __name__ == "__main__":
    server.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8000,
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
    )
    