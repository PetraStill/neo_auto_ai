import asyncio
from mcp.server.fastmcp import FastMCP
from mcp.types import TextContent

# ── Створення тестового сервера ──────────────────────────────────
mcp = FastMCP('test_server')

@mcp.tool()
def add(a: int, b: int) -> int:
    """Додати два числа."""
    return a + b

@mcp.resource('test://data')
def test_data() -> str:
    """Тестові дані."""
    return 'test data content'

# ── Тести ────────────────────────────────────────────────────────
async def test_list_tools():
    tools = await mcp.list_tools()
    assert len(tools) == 1
    assert tools[0].name == 'add'
    print('test_list_tools: PASSED')

async def test_call_tool():
    result = await mcp.call_tool('add', {'a': 5, 'b': 3})
    content, raw = result
    assert raw == {'result': 8}
    assert isinstance(content[0], TextContent)
    assert content[0].text == '8'
    print('test_call_tool: PASSED')

async def test_list_resources():
    resources = await mcp.list_resources()
    assert len(resources) == 1
    print('test_list_resources: PASSED')

async def test_read_resource():
    content = await mcp.read_resource('test://data')
    assert [part.content for part in content] == ['test data content']
    print('test_read_resource: PASSED')

async def run_tests():
    await test_list_tools()
    await test_call_tool()
    await test_list_resources()
    await test_read_resource()
    print('\nAll tests passed!')

if __name__ == "__main__":
    asyncio.run(run_tests())
