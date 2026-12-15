import asyncio
import sys
from pathlib import Path

from autogen_ext.tools.mcp import McpWorkbench, StdioServerParams

async def main() -> None:
    server = Path(__file__).with_name("02_02_demo_server.py")
    params = StdioServerParams(command=sys.executable, args=[str(server)])
    async with McpWorkbench(params) as workbench:
        tools = await workbench.list_tools()
        print([tool["name"] for tool in tools])
        result = await workbench.call_tool("add", {"a": 2, "b": 3})
        if result.is_error:
            raise RuntimeError(f"Помилка MCP: {result}")
        print(result)

if __name__ == "__main__":
    asyncio.run(main())
