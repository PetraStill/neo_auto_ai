"""Локальний MCP-сервер підтримки з вигаданими даними."""

import json
import re
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

mcp = FastMCP(
    "customer_support",
    instructions="Демонстраційні замовлення, платежі, розрахунок повернень і FAQ.",
)

ORDERS = {
    "ORD-001": {
        "status": "delivered", "total": 1250.00, "currency": "UAH",
        "date": "2026-03-15", "items": ("Laptop Stand", "USB-C Hub"),
        "customer_email": "alice@example.com",
    },
    "ORD-002": {
        "status": "shipped", "total": 890.50, "currency": "UAH",
        "date": "2026-03-20", "items": ("Wireless Mouse",),
        "tracking": "UA1234567890",
    },
    "ORD-003": {
        "status": "processing", "total": 2100.00, "currency": "UAH",
        "date": "2026-03-22", "items": ('Monitor 27"', "HDMI Cable"),
    },
}
PAYMENTS = {
    "PAY-001": {"status": "completed", "amount": 1250.00, "method": "Visa *4242"},
    "PAY-002": {"status": "pending", "amount": 890.50, "method": "Mastercard *5555"},
}
# Спрощення: 14-денне правило повернення лише описане в довідці.
# Сервер не порівнює його з датою доставки, тому process_refund його не перевіряє.
FAQ = {
    "delivery": "Доставка по Україні займає 3–5 робочих днів.",
    "refund": "За умовами прикладу заявку на повернення можна подати протягом 14 днів після доставки.",
    "payment": "Доступні Visa, Mastercard, Apple Pay і банківський переказ.",
    "tracking": "Для відстеження використовуйте номер накладної.",
    "warranty": "За умовами прикладу гарантія на електроніку становить 12 місяців.",
    "contact": "Підтримка працює з понеділка по п’ятницю, 09:00–18:00. Email: support@example.com.",
}


def tool_result(payload: Any) -> str:
    """Серіалізувати успіх; помилку виконання передати клієнту з isError=True."""
    if isinstance(payload, dict) and "error" in payload:
        raise ToolError(json.dumps(payload, ensure_ascii=False))
    return json.dumps(payload, ensure_ascii=False)


def get_order_status_payload(order_id: str) -> dict[str, Any]:
    order = ORDERS.get(order_id)
    if order is None:
        return {"error": "Замовлення не знайдено."}
    public_fields = ("status", "total", "currency", "date", "items", "tracking")
    return {"order_id": order_id, **{key: order[key] for key in public_fields if key in order}}


def get_payment_payload(payment_id: str) -> dict[str, Any]:
    payment = PAYMENTS.get(payment_id)
    if payment is None:
        return {"error": "Платіж не знайдено."}
    return {
        "payment_id": payment_id, "status": payment["status"],
        "amount": payment["amount"], "method": payment["method"],
    }


def process_refund_payload(order_id: str, reason: str) -> dict[str, Any]:
    """Розрахувати демонстраційне повернення без зміни зовнішнього стану.

    Перевіряє статус замовлення й причину; 14-денний строк не перевіряється.
    """
    order = ORDERS.get(order_id)
    if order is None:
        return {"error": "Замовлення не знайдено."}
    if order["status"] != "delivered":
        return {"error": "Потрібне доставлене замовлення.", "order_status": order["status"]}
    if not 5 <= len(reason.strip()) <= 300:
        return {"error": "Причина має містити від 5 до 300 символів."}
    return {
        "refund_id": f"REF-{order_id}", "order_id": order_id,
        "amount": order["total"], "currency": order["currency"],
        "status": "simulated", "estimated_days": 3,
    }


def search_faq_payload(query: str) -> list[dict[str, str]]:
    query = query.strip().casefold()
    terms = [word for word in re.findall(r"\w+", query) if len(word) > 3]
    results = [
        {"topic": key, "answer": value}
        for key, value in FAQ.items()
        if query and (query in key or any(word in value.casefold() for word in terms))
    ]
    return results or [{"topic": "no_results", "answer": "Відповідного запису не знайдено."}]


@mcp.tool()
def check_order_status(order_id: str) -> str:
    """Отримати статус демонстраційного замовлення за ідентифікатором ORD-XXX."""
    return tool_result(get_order_status_payload(order_id))


@mcp.tool()
def check_payment(payment_id: str) -> str:
    """Отримати статус демонстраційного платежу за ідентифікатором PAY-XXX."""
    return tool_result(get_payment_payload(payment_id))


@mcp.tool()
def process_refund(order_id: str, reason: str) -> str:
    """Змоделювати повернення для доставленого замовлення."""
    return tool_result(process_refund_payload(order_id, reason))


@mcp.tool()
def search_faq(query: str) -> str:
    """Знайти запис довідки за коротким запитом."""
    return tool_result(search_faq_payload(query))


@mcp.resource("support://info")
def support_info() -> str:
    """Надати загальний опис навчального набору даних."""
    return f"Служба підтримки. Замовлень у наборі: {len(ORDERS)}. Тем FAQ: {len(FAQ)}."


if __name__ == "__main__":
    mcp.run(transport="stdio")
