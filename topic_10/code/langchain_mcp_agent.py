"""Під'єднання локального MCP-сервера до агента LangChain."""

import argparse
import asyncio
import os
from pathlib import Path
import sys

from langchain_core.messages import AIMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

READ_ONLY = {"check_order_status", "check_payment", "search_faq"}


def support_client() -> MultiServerMCPClient:
    return MultiServerMCPClient({
        "support": {
            "transport": "stdio",
            "command": sys.executable,
            "args": [str(Path(__file__).with_name("mcp_server.py").resolve())],
        },
    })


async def main(discover_only: bool) -> None:
    client = support_client()
    tools = [tool for tool in await client.get_tools() if tool.name in READ_ONLY]
    if discover_only:
        for tool in tools:
            print(tool.name)
        return

    from langchain.agents import create_agent
    from langchain_google_genai import ChatGoogleGenerativeAI

    agent = create_agent(
        model=ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"]),
        tools=tools,
        system_prompt=(
            "Ти агент підтримки клієнтів. Перевіряй фактичні відомості про навчальні "
            "замовлення, платежі й довідку через надані інструменти."
        ),
    )
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": "Перевір статус замовлення ORD-002."}]},
        config={"recursion_limit": 12},
    )
    answer = result["messages"][-1]
    if not isinstance(answer, AIMessage) or answer.tool_calls or not answer.text.strip():
        raise RuntimeError("Агент не завершив виконання текстовою відповіддю.")
    print(answer.text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover-only", action="store_true")
    asyncio.run(main(parser.parse_args().discover_only))
