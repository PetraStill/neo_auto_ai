import asyncio
import os
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_mcp_adapters.tools import load_mcp_tools
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI

async def main():
    # ── Підключення до MCP Server ────────────────────────────────
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name('02_02_demo_server.py'))],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # ── Конвертувати MCP tools у LangChain tools ─────────
            lc_tools = await load_mcp_tools(session)
            print(f'LangChain tools: {[t.name for t in lc_tools]}')

            # ── Створити LangGraph агента з MCP tools ────────────
            llm = ChatGoogleGenerativeAI(model=os.environ['GOOGLE_MODEL'])
            agent = create_agent(llm, tools=lc_tools, name='mcp_agent')

            # ── Запуск ───────────────────────────────────────────
            result = await agent.ainvoke({
                'messages': [{'role': 'user', 'content': 'Обчисли 2 + 3 за допомогою add.'}],
            })
            print(result['messages'][-1].content)

if __name__ == "__main__":
    asyncio.run(main())
