"""Агент Google ADK з інструментами читання локального MCP-сервера."""

import argparse
import asyncio
import os
from pathlib import Path
import sys

from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.genai import types
from mcp import StdioServerParameters

READ_ONLY = ["check_order_status", "check_payment", "search_faq"]


def build_agent(model: str) -> tuple[LlmAgent, McpToolset]:
    toolset = McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=[str(Path(__file__).with_name("mcp_server.py").resolve())],
            ),
        ),
        tool_filter=READ_ONLY,
    )
    agent = LlmAgent(
        model=model,
        name="support_agent",
        instruction=(
            "Допомагай з демонстраційними замовленнями, платежами й FAQ. "
            "Для перевірки фактів використовуй надані інструменти. Відповідай українською."
        ),
        tools=[toolset],
    )
    return agent, toolset


async def main(discover_only: bool) -> None:
    model = os.environ.get("GEMINI_MODEL", "gemini-discovery-placeholder") if discover_only else os.environ["GEMINI_MODEL"]
    agent, toolset = build_agent(model)
    if discover_only:
        try:
            for tool in await toolset.get_tools():
                print(tool.name)
        finally:
            await toolset.close()
        return
    runner = InMemoryRunner(agent=agent, app_name="support_adk")
    try:
        session = await runner.session_service.create_session(
            app_name=runner.app_name, user_id="demo",
        )
        message = types.Content(
            role="user", parts=[types.Part(text="Який статус замовлення ORD-001?")],
        )
        async for event in runner.run_async(
            user_id="demo", session_id=session.id, new_message=message,
        ):
            if event.is_final_response() and event.content:
                print("".join(part.text or "" for part in event.content.parts or []))
    finally:
        await runner.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover-only", action="store_true")
    asyncio.run(main(parser.parse_args().discover_only))
