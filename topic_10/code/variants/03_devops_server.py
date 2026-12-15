"""Службові метрики з локальної фікстури й підготовка імітації перезапуску."""

import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("infra_monitor")
SERVICES = {
    "api-gateway": {
        "cpu_percent": 85, "memory_percent": 72, "uptime_seconds": 832,
        "status": "degraded", "response_seconds": 5.7,
    },
}


@mcp.tool()
def check_service(name: str) -> str:
    """Прочитати демонстраційні метрики відомого сервісу."""
    service = SERVICES.get(name)
    if service is None:
        raise ToolError("Сервіс не знайдено.")
    return json.dumps({"name": name, **service}, ensure_ascii=False)


@mcp.tool()
def restart_service(name: str) -> str:
    """Створити навчальну пропозицію перезапуску без доступу до інфраструктури."""
    if name not in SERVICES:
        raise ToolError("Сервіс не знайдено.")
    return json.dumps({
        "name": name, "action": "simulate_restart", "status": "pending_human_approval",
    }, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
