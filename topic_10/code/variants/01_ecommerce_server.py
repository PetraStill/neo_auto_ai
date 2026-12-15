"""Фікстури інтернет-магазину й моделювання запиту на повернення."""

import json

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP("ecommerce_support")

ORDERS = {
    "ORD-12345": {
        "status": "shipped", "total": 1500.0, "tracking": "UA123",
        "delay_reason": "Затримка у перевізника", "refund_eligible": True,
    },
    "ORD-67890": {"status": "delivered", "total": 890.0, "refund_eligible": True},
}


@mcp.tool()
def check_order_status(order_id: str) -> str:
    """Перевірити демонстраційне замовлення ORD-XXXXX."""
    order = ORDERS.get(order_id)
    if order is None:
        raise ToolError("Замовлення не знайдено.")
    return json.dumps({"order_id": order_id, **order}, ensure_ascii=False)


@mcp.tool()
def process_refund(order_id: str, reason: str) -> str:
    """Підготувати вигадану заявку на повернення для погодження."""
    order = ORDERS.get(order_id)
    if order is None or not order["refund_eligible"]:
        raise ToolError("Замовлення відсутнє або повернення недоступне.")
    if not 5 <= len(reason.strip()) <= 300 or not reason.isprintable():
        raise ToolError("Потрібна коректна причина.")
    return json.dumps({
        "refund_id": f"REF-{order_id}", "order_id": order_id,
        "amount": order["total"], "status": "pending_human_approval",
    }, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")
