"""Async unit tests для MCP server (tools/resources/prompts)."""

from __future__ import annotations

import json

import pytest

from hw3_mas_production import booking_store, mcp_server


def _extract_text(blocks) -> str:
    if isinstance(blocks, tuple):
        blocks = blocks[0]
    item = blocks[0]
    if hasattr(item, "text"):
        return item.text
    if hasattr(item, "content"):
        return item.content
    return str(item)


@pytest.mark.asyncio
async def test_list_tools_contains_expected():
    tools = await mcp_server.mcp.list_tools()
    names = {tool.name for tool in tools}
    assert {
        "search_hotels",
        "get_booking",
        "list_bookings",
        "book_hotel",
        "cancel_booking",
    }.issubset(names)


@pytest.mark.asyncio
async def test_search_hotels_success():
    result = await mcp_server.mcp.call_tool("search_hotels", {"city": "lisbon", "max_price_eur": 150.0})
    payload = json.loads(_extract_text(result))
    assert payload["city"] == "lisbon"
    assert payload["hotels"]


@pytest.mark.asyncio
async def test_book_hotel_pending_status():
    result = await mcp_server.mcp.call_tool(
        "book_hotel",
        {"hotel": "Lisbon Riverside Hotel", "dates": "2027-03-11/2027-03-13", "total_cost": 420.0, "currency": "EUR"},
    )
    payload = json.loads(_extract_text(result))
    assert payload["status"] == "pending_human_approval"
    assert payload["currency"] == "EUR"


@pytest.mark.asyncio
async def test_book_hotel_invalid_dates_returns_error():
    with pytest.raises(Exception):
        await mcp_server.mcp.call_tool(
            "book_hotel",
            {"hotel": "Lisbon Riverside Hotel", "dates": "2027-03-13/2027-03-11", "total_cost": 420.0, "currency": "EUR"},
        )


@pytest.mark.asyncio
async def test_get_booking_not_found():
    with pytest.raises(Exception):
        await mcp_server.mcp.call_tool("get_booking", {"booking_id": "BK-9999"})


@pytest.mark.asyncio
async def test_cancel_booking_not_found():
    with pytest.raises(Exception):
        await mcp_server.mcp.call_tool("cancel_booking", {"booking_id": "BK-4040", "reason": "unit"})


@pytest.mark.asyncio
async def test_list_resources_contains_expected():
    resources = await mcp_server.mcp.list_resources()
    uris = {str(resource.uri) for resource in resources}
    assert "travel://cities" in uris
    assert "travel://policies" in uris


@pytest.mark.asyncio
async def test_read_resources():
    cities = await mcp_server.mcp.read_resource("travel://cities")
    policies = await mcp_server.mcp.read_resource("travel://policies")
    assert "cities" in _extract_text(cities)
    assert "cancellation" in _extract_text(policies)


@pytest.mark.asyncio
async def test_list_prompts_contains_trip_summary():
    prompts = await mcp_server.mcp.list_prompts()
    names = [prompt.name for prompt in prompts]
    assert "trip_summary" in names


@pytest.mark.asyncio
async def test_get_prompt_render():
    prompt = await mcp_server.mcp.get_prompt(
        "trip_summary",
        {"traveler_name": "Іван", "city": "lisbon", "days": 3, "tone": "friendly"},
    )
    assert "Іван" in str(prompt)


@pytest.mark.asyncio
async def test_confirm_booking_approved_stores_record():
    """confirm_booking_approved має записати бронювання у сховище зі статусом confirmed."""
    result = await mcp_server.mcp.call_tool(
        "confirm_booking_approved",
        {
            "hotel": "Grand Hotel Paris",
            "dates": "2027-07-01/2027-07-05",
            "total_cost": 800.0,
            "currency": "EUR",
        },
    )
    payload = json.loads(_extract_text(result))
    # Запис має бути збережений з підтвердженим статусом
    assert payload.get("id", "").startswith("BK-"), f"Unexpected payload: {payload}"
    assert payload.get("status") == "confirmed"
    assert payload.get("hotel") == "Grand Hotel Paris"
    # Перевіряємо, що запис дійсно у сховищі
    all_bookings = booking_store.list_bookings()
    ids = [b["id"] for b in all_bookings]
    assert payload["id"] in ids


@pytest.mark.asyncio
async def test_cancel_booking_approved_changes_status():
    """cancel_booking_approved після схвалення HITL має змінити статус на cancelled."""
    # Спочатку підтверджуємо бронювання через confirm_booking_approved
    confirm_result = await mcp_server.mcp.call_tool(
        "confirm_booking_approved",
        {
            "hotel": "Vienna Palace",
            "dates": "2027-08-10/2027-08-12",
            "total_cost": 450.0,
            "currency": "EUR",
        },
    )
    booking_id = json.loads(_extract_text(confirm_result))["id"]

    # Тепер скасовуємо через cancel_booking_approved
    cancel_result = await mcp_server.mcp.call_tool(
        "cancel_booking_approved",
        {"booking_id": booking_id, "reason": "test_cancellation"},
    )
    cancel_payload = json.loads(_extract_text(cancel_result))
    assert cancel_payload.get("booking_id") == booking_id
    assert cancel_payload.get("new_status") == "cancelled"
    assert cancel_payload.get("old_status") == "confirmed"

    # Перевіряємо що статус дійсно змінений у сховищі
    all_bookings = booking_store.list_bookings()
    record = next((b for b in all_bookings if b["id"] == booking_id), None)
    assert record is not None
    assert record["status"] == "cancelled"


@pytest.mark.asyncio
async def test_tools_list_includes_new_tools():
    """Перевіряє, що confirm_booking_approved та cancel_booking_approved зареєстровані."""
    tools = await mcp_server.mcp.list_tools()
    names = {tool.name for tool in tools}
    assert "confirm_booking_approved" in names, f"Tool missing; found: {names}"
    assert "cancel_booking_approved" in names, f"Tool missing; found: {names}"


@pytest.fixture(autouse=True)
def _isolated_store(tmp_path, monkeypatch):
    bookings = tmp_path / "bookings.json"
    monkeypatch.setattr(booking_store, "BOOKINGS_FILE", bookings)
    monkeypatch.setattr(mcp_server, "list_bookings_store", lambda traveler: booking_store.list_bookings(traveler))
    monkeypatch.setattr(mcp_server, "cancel_booking_store", lambda booking_id, reason: booking_store.cancel_booking(booking_id, reason))
    monkeypatch.setattr(mcp_server, "confirm_booking", booking_store.confirm_booking)
    monkeypatch.setattr(mcp_server, "validate_booking_fields", booking_store.validate_booking_fields)

