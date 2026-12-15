import os
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from google.adk import Agent
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from mcp import StdioServerParameters

@asynccontextmanager
async def multi_mcp_agent():
    async with AsyncExitStack() as stack:
        toolsets = []
        for script, names in [
            ("02_02_demo_server.py", ["add"]),
            ("06_01_analytics_db.py", ["query_sales"]),
        ]:
            params = StdioServerParameters(
                command=sys.executable, args=[str(Path(__file__).with_name(script))]
            )
            toolset = McpToolset(
                connection_params=StdioConnectionParams(server_params=params),
                tool_filter=names,
            )
            stack.push_async_callback(toolset.close)
            toolsets.append(toolset)

        yield Agent(
            name="multi_mcp_assistant",
            model=os.environ["GOOGLE_MODEL"],
            instruction="Користуйся відповідним інструментом для підрахунків і звітів.",
            tools=toolsets,
        )
