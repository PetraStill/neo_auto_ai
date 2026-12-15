"""Тести MCP payload логіки для Travel Planner."""

from __future__ import annotations

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from task_002_travel_mas import mcp_server


def test_weather_lookup_success():
    data = mcp_server.weather_lookup_payload("lisbon", "2027-03-11")
    assert data["condition"] == "вітряно"
    assert data["temperature_c"] == 20


def test_weather_lookup_unknown_city():
    assert "error" in mcp_server.weather_lookup_payload("berlin", "2027-03-11")


def test_weather_lookup_invalid_calendar_date():
    assert "error" in mcp_server.weather_lookup_payload("lisbon", "2027-99-99")


def test_currency_convert_success():
    data = mcp_server.currency_convert_payload(600.0, "EUR", "UAH")
    assert data["to_currency"] == "UAH"
    assert data["converted_amount"] > 0


def test_currency_convert_unknown_currency():
    assert "error" in mcp_server.currency_convert_payload(100.0, "EUR", "PLN")


def test_currency_convert_rejects_bool_amount():
    assert "error" in mcp_server.currency_convert_payload(True, "EUR", "UAH")


def test_booking_pending_by_default():
    payload = mcp_server.booking_confirm_payload("Test Hotel", "2027-03-11/2027-03-13", 420.0, "EUR")
    assert payload["status"] == "pending_human_approval"
    assert payload["currency"] == "EUR"


def test_booking_rejects_invalid_dates():
    payload = mcp_server.booking_confirm_payload("Lisbon Hotel", "2027-03-13/2027-03-11", 300.0, "EUR")
    assert "error" in payload


def test_booking_rejects_negative_cost():
    payload = mcp_server.booking_confirm_payload("Lisbon Hotel", "2027-03-11/2027-03-13", -5.0, "EUR")
    assert "error" in payload


def test_tool_result_raises_tool_error():
    with pytest.raises(ToolError):
        mcp_server.tool_result({"error": "boom"})



def test_stdio_tool_registry_and_guarded_calls():
    import asyncio
    import sys

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    from task_002_travel_mas.mcp_tools import GuardedMcpCaller

    async def check():
        params = StdioServerParameters(command=sys.executable, args=[mcp_server.__file__])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                registry = await session.list_tools()
                assert {tool.name for tool in registry.tools} == {
                    "weather_lookup", "attraction_search", "currency_convert", "booking_confirm",
                }
                invalid = await session.call_tool("currency_convert", {
                    "amount": True, "from_currency": "EUR", "to_currency": "UAH",
                })
                assert invalid.isError
        payload = await GuardedMcpCaller().call("booking_agent", "booking_confirm", {
            "hotel": "Test Hotel", "dates": "2027-03-11/2027-03-13", "total_cost": 420, "currency": "GBP",
        })
        assert payload["status"] == "pending_human_approval"
        assert payload["currency"] == "GBP"

    asyncio.run(check())
