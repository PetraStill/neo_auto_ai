"""Клієнтські обгортки MCP tools з рольовою авторизацією."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys
from typing import Any

from langsmith import trace
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent

from .guardrails import sanitize_tool_output
from .tool_guard import ToolGuardrail


async def _call_tool(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("mcp_server.py").resolve())],
    )
    async with asyncio.timeout(20):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, args)
    if result.isError:
        raise RuntimeError(f"MCP tool `{tool_name}` returned isError=True")
    if len(result.content) != 1 or not isinstance(result.content[0], TextContent):
        raise RuntimeError("MCP повернув неочікуваний формат.")
    payload = json.loads(result.content[0].text)
    if isinstance(payload, dict):
        return payload
    raise RuntimeError("Очікувався JSON-об'єкт від MCP tool.")


class GuardedMcpCaller:
    """Усі tool calls йдуть через allowlist + валідацію аргументів."""

    def __init__(self, guard: ToolGuardrail | None = None) -> None:
        self.guard = guard or ToolGuardrail()

    async def call(self, role: str, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        allowed, reason = self.guard.authorize(role, tool_name, args)
        if not allowed:
            raise PermissionError(reason)
        with trace(tool_name, run_type="tool", metadata={"role": role}) as span:
            payload = await _call_tool(tool_name, args)
            span.end(outputs={"status": "ok"})
        # Захист від непрямих інструкцій з tool output.
        sanitized: dict[str, Any] = {}
        for key, value in payload.items():
            if isinstance(value, str):
                sanitized[key] = sanitize_tool_output(value)
            elif isinstance(value, list):
                sanitized[key] = [sanitize_tool_output(item) if isinstance(item, str) else item for item in value]
            else:
                sanitized[key] = value
        return sanitized

