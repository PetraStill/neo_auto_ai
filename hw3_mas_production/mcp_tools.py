"""MCP клієнт і безпечний виклик tools через stdio."""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent

from .guardrails import tool_guardrail
from . import booking_store  # для передачі TRAVEL_BOOKINGS_FILE підпроцесу


def _mcp_params() -> StdioServerParameters:
    """Побудувати StdioServerParameters з поточним шляхом сховища бронювань."""
    # Передаємо поточний BOOKINGS_FILE у env підпроцесу, щоб обидва
    # (головний процес і MCP-підпроцес) використовували той самий файл.
    # Це дозволяє тестам змінювати booking_store.BOOKINGS_FILE і отримувати
    # узгоджені дані через MCP.
    env = {"TRAVEL_BOOKINGS_FILE": str(booking_store.BOOKINGS_FILE)}
    return StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("mcp_server.py").resolve())],
        env=env,
    )


async def _call_tool(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    params = _mcp_params()
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from jsonschema import validate
    client = MultiServerMCPClient({"travel":dict(transport="stdio",command=params.command,args=params.args,env=params.env)})
    async with asyncio.timeout(20):
        tools = {t.name:t for t in await client.get_tools()}
        tool = tools[tool_name]
        validate(args, tool.args_schema)
        data = await tool.ainvoke(args)
    if isinstance(data,list):
        data = data[0]["text"]
    payload = json.loads(data.removeprefix(f"Error executing tool {tool_name}: "))
    if not isinstance(payload, dict):
        raise RuntimeError("MCP повернув не-об'єкт.")
    return payload


@contextmanager
def guarded(role, name):
    """Common permission boundary for local calls, tools and resources."""
    if not tool_guardrail(role, name):
        raise PermissionError(f"{role} has no access to {name}")
    try:
        yield
    except (PermissionError, ValueError, TimeoutError):
        raise
    except Exception as exc:
        raise RuntimeError(f"{name}: {type(exc).__name__}") from exc


async def read_resource(uri: str, role: str) -> str:
    with guarded(role, uri):
        return await _read_resource(uri)


async def _read_resource(uri: str) -> str:
    """Прочитати MCP resource за URI."""
    params = _mcp_params()
    async with asyncio.timeout(20):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.read_resource(uri)
    if not result.contents:
        raise RuntimeError(f"Empty resource: {uri}")
    content = result.contents[0]
    text = getattr(content, "text", None)
    if not isinstance(text, str):
        raise RuntimeError(f"Unexpected resource type for {uri}")
    return text


class GuardedMcpCaller:
    """Виклики MCP tools через allowlist per-agent."""

    async def call(self, agent_name: str, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        with guarded(agent_name, tool_name):
            return await _call_tool(tool_name, args)


def local(role, tool, args):
    from .guardrails import sanitize_tool_output
    with guarded(role, tool.name):
        tool.args_schema.model_validate(args)
        result = str(tool.invoke(args))
        clean, tainted = sanitize_tool_output(result)
        return "[SANITIZED]" if tainted else clean
