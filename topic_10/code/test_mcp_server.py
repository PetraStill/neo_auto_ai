"""Модульні тести навчальних даних і правил MCP-сервера."""

import json

from mcp.server.fastmcp.exceptions import ToolError
import pytest

from mcp_server import (
    get_order_status_payload,
    get_payment_payload,
    process_refund_payload,
    search_faq_payload,
    tool_result,
)


def test_check_order_existing():
    data = get_order_status_payload("ORD-001")
    assert data["status"] == "delivered"
    assert data["total"] == 1250.00


def test_check_order_hides_pii():
    assert "customer_email" not in get_order_status_payload("ORD-001")


def test_check_order_not_found():
    assert "error" in get_order_status_payload("INVALID")


def test_check_payment_existing():
    data = get_payment_payload("PAY-001")
    assert data["status"] == "completed"
    assert data["amount"] == 1250.00


def test_check_payment_not_found():
    assert "error" in get_payment_payload("PAY-999")


def test_refund_success():
    data = process_refund_payload("ORD-001", "Дефект товару")
    assert data["status"] == "simulated"
    assert data["amount"] == 1250.00


def test_refund_wrong_status():
    data = process_refund_payload("ORD-003", "Передумав")
    assert "error" in data
    assert data["order_status"] == "processing"


def test_refund_short_reason():
    assert "error" in process_refund_payload("ORD-001", "bad")


def test_search_faq_found():
    data = search_faq_payload("delivery")
    assert any("доставка" in item["answer"].lower() for item in data)


def test_search_faq_not_found():
    for query in ("xyznonexistent", "", "  "):
        assert search_faq_payload(query)[0]["topic"] == "no_results"


def test_tool_result_serializes_success():
    data = json.loads(tool_result(get_order_status_payload("ORD-001")))
    assert data["status"] == "delivered"


def test_tool_result_raises_tool_error_for_execution_errors():
    with pytest.raises(ToolError, match="Замовлення не знайдено"):
        tool_result(get_order_status_payload("INVALID"))
