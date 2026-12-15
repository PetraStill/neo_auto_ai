import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import aiosqlite
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("async_demo")
# Повний список джерел визначає застосунок. Клієнт передає лише назву.
SOURCES = {"example": "https://example.com/"}
REPORTS = {"orders": "SELECT id, label FROM orders ORDER BY id"}

@mcp.tool()
async def fetch_url(source: Literal["example"]) -> str:
    """Прочитати до 5000 символів із дозволеного HTTPS-джерела."""
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
        async with client.stream("GET", SOURCES[source]) as response:
            response.raise_for_status()
            chunks = []
            remaining = 5000
            async for chunk in response.aiter_text():
                chunks.append(chunk[:remaining])
                remaining -= len(chunks[-1])
                if remaining == 0:
                    break
            return "".join(chunks)

@mcp.tool()
async def query_db(report: Literal["orders"]) -> str:
    """Прочитати звіт про замовлення з локальної демонстраційної SQLite."""
    with TemporaryDirectory() as workdir:
        path = Path(workdir) / "demo.db"
        async with aiosqlite.connect(path) as database:
            await database.execute("CREATE TABLE orders (id INTEGER, label TEXT)")
            await database.execute("INSERT INTO orders VALUES (?, ?)", (1, "Демо"))
            await database.commit()
        async with aiosqlite.connect(path.as_uri() + "?mode=ro", uri=True) as database:
            database.row_factory = aiosqlite.Row
            async with database.execute(REPORTS[report]) as cursor:
                return json.dumps([dict(row) for row in await cursor.fetchall()], ensure_ascii=False)

if __name__ == "__main__":
    mcp.run(transport="stdio")
