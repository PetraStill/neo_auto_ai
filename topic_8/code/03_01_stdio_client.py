import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent, TextResourceContents

async def main() -> None:
    script = Path(__file__).with_name("02_02_demo_server.py")
    params = StdioServerParameters(command=sys.executable, args=[str(script)])

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("Інструменти:", [t.name for t in (await session.list_tools()).tools])
            print("Ресурси:", [str(r.uri) for r in (await session.list_resources()).resources])
            templates = await session.list_resource_templates()
            print("Шаблони ресурсів:", [r.uriTemplate for r in templates.resourceTemplates])
            result = await session.call_tool("add", {"a": 2, "b": 3})
            if result.isError:
                raise RuntimeError(f"add повернув помилку: {result.content}")
            for block in result.content:
                if isinstance(block, TextContent):
                    print("add(2, 3) =", block.text)
            resource = await session.read_resource("config://app/settings")
            for block in resource.contents:
                if isinstance(block, TextResourceContents):
                    print(block.text)
            print("Промпти:", [p.name for p in (await session.list_prompts()).prompts])

if __name__ == "__main__":
    asyncio.run(main())
