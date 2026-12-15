"""Агрегати продажів, навчальні аномалії та попередній запит на експорт."""

from decimal import Decimal
import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("data_analysis")
SALES_DATA = {
    ("2026-Q1", "West"): {"revenue": 245_000, "orders": 980},
    ("2026-Q1", "Central"): {"revenue": 310_000, "orders": 1_105},
}
ANOMALIES = {
    ("2026-Q1", "revenue"): [
        {"month": "2026-02", "issue": "Навчальний приклад стрибка виручки"},
        {"month": "2026-03", "issue": "Навчальний приклад спаду виручки"},
    ],
}


def encode(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)


def average_check(revenue: int, orders: int) -> str | None:
    if not orders:
        return None
    return str((Decimal(revenue) / orders).quantize(Decimal("0.01")))


@mcp.tool()
def load_sales_data(period: str, region: str) -> str:
    """Отримати агрегати для заданих періоду й регіону."""
    data = SALES_DATA.get((period, region))
    if data is None:
        raise ToolError("Дані для періоду або регіону відсутні.")
    return encode({
        "period": period, "region": region, **data,
        "avg_check": average_check(data["revenue"], data["orders"]),
    })


@mcp.tool()
def calculate_kpis(period: str, metric: str, group_by: str) -> str:
    """Обчислити виручку, замовлення або середній чек наведених груп."""
    if metric not in {"revenue", "orders", "avg_check"} or group_by not in {"region", "total"}:
        raise ToolError("Невідома метрика або поле групування.")
    groups = {region: row for (quarter, region), row in SALES_DATA.items() if quarter == period}
    if not groups:
        raise ToolError("Період відсутній.")
    if group_by == "total":
        groups = {"total": {key: sum(row[key] for row in groups.values()) for key in ("revenue", "orders")}}
    values = {
        group: (
            average_check(row["revenue"], row["orders"]) if metric == "avg_check" else row[metric]
        )
        for group, row in groups.items()
    }
    return encode({"period": period, "metric": metric, "group_by": group_by, "result": values})


@mcp.tool()
def detect_sales_anomalies(period: str, metric: str) -> str:
    """Прочитати заздалегідь задані аномалії виручки для навчальної вправи."""
    anomalies = ANOMALIES.get((period, metric))
    if anomalies is None:
        raise ToolError("Перевірку для цієї пари періоду й метрики не налаштовано.")
    return encode({"period": period, "metric": metric, "source": "fixture", "anomalies": anomalies})


@mcp.tool()
def export_dashboard(report_name: str, format: str) -> str:
    """Підготувати метадані запиту на експорт навчального дашборда."""
    if not 1 <= len(report_name.strip()) <= 120 or format not in {"csv", "json"}:
        raise ToolError("Некоректна назва або формат.")
    return encode({"report_name": report_name.strip(), "format": format, "status": "pending_human_approval"})


if __name__ == "__main__":
    mcp.run(transport="stdio")
