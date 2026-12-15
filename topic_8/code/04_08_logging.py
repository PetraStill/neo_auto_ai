import logging
from mcp.server.fastmcp import FastMCP

# ── Налаштування логування ───────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s',
)
logger = logging.getLogger('mcp_server')

mcp = FastMCP(name='logged_server', log_level='INFO')

@mcp.tool()
def search(query: str) -> str:
    """Пошук даних.

    Args:
        query: Пошуковий запит.
    """
    logger.info("Пошуковий запит отримано")
    return f"Результати для: {query}"

if __name__ == "__main__":
    mcp.run(transport="stdio")
