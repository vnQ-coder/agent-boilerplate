"""
Custom MCP Server Template — build your own tool server.

MCP servers expose tools, resources, and prompts to any MCP-compatible client
(Claude Desktop, Claude Code, LangChain, CrewAI, etc.)

Run: python example_mcp_server.py
"""
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types
import json
import httpx


app = Server("my-custom-server")


# ── Resources (data the agent can read) ───────────────────────────────────────
@app.list_resources()
async def list_resources() -> list[types.Resource]:
    return [
        types.Resource(
            uri="config://app-settings",
            name="App Settings",
            description="Current application configuration",
            mimeType="application/json",
        )
    ]


@app.read_resource()
async def read_resource(uri: str) -> str:
    if uri == "config://app-settings":
        return json.dumps({"version": "1.0", "env": "production"}, indent=2)
    raise ValueError(f"Unknown resource: {uri}")


# ── Tools (actions the agent can take) ────────────────────────────────────────
@app.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="fetch_data",
            description="Fetch data from an external API endpoint.",
            inputSchema={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The API URL to fetch"},
                    "method": {"type": "string", "enum": ["GET", "POST"], "default": "GET"},
                },
                "required": ["url"],
            },
        ),
        types.Tool(
            name="transform_data",
            description="Apply a transformation to JSON data.",
            inputSchema={
                "type": "object",
                "properties": {
                    "data": {"type": "object"},
                    "operation": {"type": "string", "enum": ["flatten", "sort_keys", "to_csv"]},
                },
                "required": ["data", "operation"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    if name == "fetch_data":
        async with httpx.AsyncClient() as client:
            response = await client.request(
                method=arguments.get("method", "GET"),
                url=arguments["url"],
                timeout=10,
            )
            return [types.TextContent(type="text", text=response.text)]

    if name == "transform_data":
        data = arguments["data"]
        op = arguments["operation"]
        if op == "flatten":
            def flatten(d, prefix=""):
                out = {}
                for k, v in d.items():
                    if isinstance(v, dict):
                        out.update(flatten(v, f"{prefix}{k}."))
                    else:
                        out[f"{prefix}{k}"] = v
                return out
            result = flatten(data)
        elif op == "sort_keys":
            result = dict(sorted(data.items()))
        else:
            result = data
        return [types.TextContent(type="text", text=json.dumps(result, indent=2))]

    raise ValueError(f"Unknown tool: {name}")


# ── Prompts (reusable prompt templates) ──────────────────────────────────────
@app.list_prompts()
async def list_prompts() -> list[types.Prompt]:
    return [
        types.Prompt(
            name="analyze-data",
            description="Analyze a dataset and provide insights.",
            arguments=[
                types.PromptArgument(name="dataset", description="JSON dataset to analyze", required=True)
            ],
        )
    ]


@app.get_prompt()
async def get_prompt(name: str, arguments: dict) -> types.GetPromptResult:
    if name == "analyze-data":
        return types.GetPromptResult(
            messages=[
                types.PromptMessage(
                    role="user",
                    content=types.TextContent(
                        type="text",
                        text=f"Analyze this dataset and provide key insights, trends, and anomalies:\n\n{arguments['dataset']}"
                    ),
                )
            ]
        )
    raise ValueError(f"Unknown prompt: {name}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(stdio_server(app))
