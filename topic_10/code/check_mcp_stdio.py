"""Інтеграційна перевірка MCP через stdio без звернення до моделі."""

import asyncio
import json
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent


async def check() -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("mcp_server.py").resolve())],
    )
    async with asyncio.timeout(15):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert {tool.name for tool in tools.tools} == {
                    "check_order_status", "check_payment", "process_refund", "search_faq",
                }
                resources = await session.list_resources()
                assert {str(resource.uri) for resource in resources.resources} == {"support://info"}
                resource = await session.read_resource(resources.resources[0].uri)
                assert resource.contents
                result = await session.call_tool("check_order_status", {"order_id": "ORD-002"})
                assert not result.isError and isinstance(result.content[0], TextContent)
                payload = json.loads(result.content[0].text)
                assert payload["status"] == "shipped" and "customer_email" not in payload
                failed = await session.call_tool("check_order_status", {"order_id": "INVALID"})
                assert failed.isError and "Замовлення не знайдено" in failed.content[0].text


if __name__ == "__main__":
    asyncio.run(check())
    print("Перевірено MCP tools, resources і виклик через stdio.")
