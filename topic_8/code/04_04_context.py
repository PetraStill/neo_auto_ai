import asyncio
from typing import Annotated

from pydantic import Field
from mcp.server.fastmcp import FastMCP, Context

mcp = FastMCP('context_demo')

@mcp.tool()
def get_session_info(ctx: Context) -> str:
    """Отримати інформацію про поточну сесію."""
    return (
        f'Server: {ctx.fastmcp.name}\n'
        f'Request ID: {ctx.request_id}'
    )

@mcp.tool()
async def log_and_process(data: str, ctx: Context) -> str:
    """Обробити дані з логуванням.

    Args:
        data: Дані для обробки.
    """
    await ctx.info('Почато оброблення тексту')
    result = f'Processed: {data.upper()}'
    return result

@mcp.tool()
async def send_progress(steps: Annotated[int, Field(ge=1, le=50)], ctx: Context) -> str:
    """Виконати задачу з відображенням прогресу.

    Args:
        steps: Кількість кроків.
    """
    for i in range(steps):
        # Надіслати progress notification клієнту
        await ctx.report_progress(
            progress=i + 1,
            total=steps,
        )
        await asyncio.sleep(0.1)
    return f'Completed {steps} steps'

if __name__ == '__main__':
    mcp.run(transport='stdio')
