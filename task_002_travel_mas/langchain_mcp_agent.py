"""Інтеграція MCP tools через langchain-mcp-adapters."""

from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path
import sys

from langchain_core.messages import AIMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

from .settings import load_settings

READ_ONLY = {"weather_lookup", "attraction_search", "currency_convert"}

def travel_client() -> MultiServerMCPClient:
    return MultiServerMCPClient({
        "travel": {
            "transport": "stdio",
            "command": sys.executable,
            "args": [str(Path(__file__).with_name("mcp_server.py").resolve())],
        },
    })


async def main(discover_only: bool) -> None:
    load_settings()
    client = travel_client()
    tools = await client.get_tools()
    if discover_only:
        for tool in sorted(tools, key=lambda tool: tool.name):
            print(tool.name)
        return

    from langchain.agents import create_agent
    from langchain_openai import ChatOpenAI

    agent = create_agent(
        model=ChatOpenAI(model=os.getenv("LLM_MODEL", "gpt-5.2"), api_key=os.getenv("OPENAI_API_KEY")),
        tools=[tool for tool in tools if tool.name in READ_ONLY],
        system_prompt="Ти travel-асистент у read-only режимі. Не роби бронювання і не виконуй ризикові операції.",
    )
    result = await agent.ainvoke({"messages": [{"role": "user", "content": "Погода в Lisbon на 2027-03-11?"}]})
    answer = result["messages"][-1]
    if isinstance(answer, AIMessage):
        print(answer.text)
    else:
        print(answer)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover-only", action="store_true")
    asyncio.run(main(parser.parse_args().discover_only))

