"""Фіксована видача дослідження і підготовка звіту до схвалення."""

import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("research_server")
FIXTURES = [
    {"doc_id": "DOC-01", "title": "Оркестрація агентів", "snippet": "Вигаданий запис про графи."},
    {"doc_id": "DOC-02", "title": "Трасування агентів", "snippet": "Вигаданий запис про спостережуваність."},
]


@mcp.tool()
def search_web(query: str) -> str:
    """Знайти навчальні записи в локальній фікстурі."""
    normalized = query.strip().casefold()
    matches = [
        item for item in FIXTURES
        if normalized and normalized in (item["title"] + " " + item["snippet"]).casefold()
    ]
    return json.dumps({"source": "fixture", "results": matches}, ensure_ascii=False)


@mcp.tool()
def save_report(title: str, content: str) -> str:
    """Підготувати опис майбутнього збереження, не змінюючи файлової системи."""
    if not 1 <= len(title.strip()) <= 120 or not 1 <= len(content.strip()) <= 25_000:
        raise ToolError("Некоректний заголовок або обсяг звіту.")
    return json.dumps({
        "status": "pending_human_approval", "title": title.strip(), "chars": len(content),
    }, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
