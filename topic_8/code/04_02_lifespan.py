import logging
from contextlib import asynccontextmanager
from typing import Literal

from mcp.server.fastmcp import Context, FastMCP

logger = logging.getLogger(__name__)

@asynccontextmanager
async def app_lifespan(server: FastMCP):
    db = {"connected": True, "host": "localhost"}
    logger.info("Відкрито демонстраційне з’єднання")
    try:
        yield {"db": db}
    finally:
        db["connected"] = False
        logger.info("Закрито демонстраційне з’єднання")

mcp = FastMCP("db_server", lifespan=app_lifespan)

@mcp.tool()
def query_db(report: Literal["orders", "customers"], ctx: Context) -> str:
    """Отримати один із двох демонстраційних звітів."""
    db = ctx.request_context.lifespan_context["db"]
    if not db["connected"]:
        raise RuntimeError("Демонстраційне з’єднання закрито")
    return f"Звіт: {report}. Джерело: {db['host']}"

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mcp.run(transport="stdio")
