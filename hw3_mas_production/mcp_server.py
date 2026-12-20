"""MCP server для travel-домену (tools, resources, prompts)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import StrictFloat

try:
    from .booking_store import cancel_booking as cancel_booking_store
    from .booking_store import confirm_booking, list_bookings as list_bookings_store, validate_booking_fields
except ImportError:  # pragma: no cover
    from booking_store import cancel_booking as cancel_booking_store
    from booking_store import confirm_booking, list_bookings as list_bookings_store, validate_booking_fields

mcp = FastMCP(
    name="travel_support_server",
    instructions="Демонстраційний travel MCP server: бронювання, довідники і шаблони.",
)

HOTELS_BY_CITY = {
    "lisbon": [{"name": "Lisbon Riverside Hotel", "price_eur": 140}, {"name": "Alfama Inn", "price_eur": 95}],
    "paris": [{"name": "Hotel Lumiere", "price_eur": 170}, {"name": "Metro Budget Stay", "price_eur": 90}],
    "rome": [{"name": "Forum Suites", "price_eur": 150}, {"name": "Trastevere Home", "price_eur": 120}],
    "barcelona": [{"name": "Gothic Plaza", "price_eur": 160}, {"name": "Ramblas Rooms", "price_eur": 110}],
}

POLICIES = {
    "cancellation": "Гнучкі тарифи: без штрафу до 48 годин до check-in. Non-refundable: кошти не повертаються.",
    "visa": "Для Шенгену орієнтуйтесь на правило 90/180 та перевіряйте вимоги ETIAS перед поїздкою.",
    "support_sla": "Підтримка відповідає в межах 2-6 годин залежно від навантаження.",
}


def tool_result(payload: Any) -> str:
    """Серіалізувати payload, а error перетворити на ToolError."""
    if isinstance(payload, dict) and "error" in payload:
        raise ToolError(json.dumps(payload, ensure_ascii=False))
    return json.dumps(payload, ensure_ascii=False)


def search_hotels_payload(city: str, max_price_eur: float = 300.0) -> dict[str, Any]:
    city_key = city.strip().lower()
    if city_key not in HOTELS_BY_CITY:
        return {"error": f"City {city} not supported."}
    if type(max_price_eur) is bool or max_price_eur <= 0:
        return {"error": "max_price_eur must be a positive number."}
    hotels = [row for row in HOTELS_BY_CITY[city_key] if row["price_eur"] <= float(max_price_eur)]
    return {"city": city_key, "max_price_eur": float(max_price_eur), "hotels": hotels}


def get_booking_payload(booking_id: str) -> dict[str, Any]:
    if not booking_id.strip():
        return {"error": "booking_id is required."}
    for item in list_bookings_store(""):
        if item.get("id") == booking_id:
            return item
    return {"error": f"Booking {booking_id} not found."}


def list_bookings_payload(traveler: str = "") -> dict[str, Any]:
    records = list_bookings_store(traveler)
    return {"traveler": traveler, "count": len(records), "bookings": records}


def book_hotel_payload(hotel: str, dates: str, total_cost: float, currency: str) -> dict[str, Any]:
    valid, reason = validate_booking_fields(hotel, dates, total_cost, currency)
    if not valid:
        return {"error": reason}
    return {
        "status": "pending_human_approval",
        "hotel": hotel.strip(),
        "dates": dates,
        "total_cost": round(float(total_cost), 2),
        "currency": currency,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
    }


def cancel_booking_payload(booking_id: str, reason: str) -> dict[str, Any]:
    if not reason.strip():
        return {"error": "reason is required."}
    try:
        return cancel_booking_store(booking_id, reason.strip())
    except ValueError as error:
        return {"error": str(error)}


@mcp.tool()
def search_hotels(city: str, max_price_eur: StrictFloat = 300.0) -> str:
    """Знайти готелі в місті за ціновим фільтром.

    Args:
        city: Місто англійською, наприклад lisbon або paris.
        max_price_eur: Верхня межа ціни за ніч у EUR.
    Returns:
        JSON з масивом hotel-об'єктів (name, price_eur).
    """
    return tool_result(search_hotels_payload(city, max_price_eur))


@mcp.tool()
def get_booking(booking_id: str) -> str:
    """Повернути запис бронювання за ID.

    Args:
        booking_id: Ідентифікатор формату BK-XXXX.
    Returns:
        JSON з деталями бронювання або помилкою.
    """
    return tool_result(get_booking_payload(booking_id))


@mcp.tool()
def list_bookings(traveler: str = "") -> str:
    """Повернути список бронювань (demo read-only операція).

    Args:
        traveler: Маркер користувача (у mock-даних не впливає на фільтр).
    Returns:
        JSON зі списком і кількістю бронювань.
    """
    return tool_result(list_bookings_payload(traveler))


@mcp.tool()
def book_hotel(hotel: str, dates: str, total_cost: StrictFloat, currency: str) -> str:
    """Підготувати ризикову дію бронювання (без запису у сховище).

    Args:
        hotel: Назва готелю.
        dates: Період бронювання у форматі YYYY-MM-DD/YYYY-MM-DD.
        total_cost: Загальна вартість бронювання.
        currency: Валюта вартості (EUR|USD|GBP|UAH).
    Returns:
        JSON зі статусом pending_human_approval для подальшого HITL.
    """
    return tool_result(book_hotel_payload(hotel, dates, total_cost, currency))


@mcp.tool()
def cancel_booking(booking_id: str, reason: str) -> str:
    """Скасувати бронювання (ризикова side-effect дія).

    Args:
        booking_id: Ідентифікатор бронювання BK-XXXX.
        reason: Причина скасування для аудиту.
    Returns:
        JSON зі зміною статусу або помилкою.
    """
    return tool_result(cancel_booking_payload(booking_id, reason))


@mcp.tool()
def confirm_booking_approved(hotel: str, dates: str, total_cost: StrictFloat, currency: str) -> str:
    """Зберегти бронювання у постійне сховище після схвалення HITL.

    Відрізняється від book_hotel: фактично записує у файл бронювань.

    Args:
        hotel: Назва готелю.
        dates: Дати YYYY-MM-DD/YYYY-MM-DD.
        total_cost: Загальна вартість числом.
        currency: Валюта (EUR|USD|GBP|UAH).
    Returns:
        JSON з ID і деталями нового бронювання.
    """
    valid, reason = validate_booking_fields(hotel, dates, float(total_cost), currency)
    if not valid:
        return tool_result({"error": reason})
    try:
        record = confirm_booking(hotel=hotel, dates=dates, total_cost=float(total_cost), currency=currency)
        return tool_result(record)
    except ValueError as exc:
        return tool_result({"error": str(exc)})


@mcp.tool()
def cancel_booking_approved(booking_id: str, reason: str = "user_request") -> str:
    """Скасувати бронювання у сховищі після схвалення HITL.

    Args:
        booking_id: Ідентифікатор формату BK-XXXX.
        reason: Причина скасування для аудиту.
    Returns:
        JSON зі зміненим статусом (old_status, new_status).
    """
    try:
        result = cancel_booking_store(booking_id, reason if reason.strip() else "user_request")
        return tool_result(result)
    except ValueError as exc:
        return tool_result({"error": str(exc)})


@mcp.resource("travel://cities")
def cities_resource() -> str:
    """Read-only довідник підтримуваних міст, валют і прикладів готелів."""
    return json.dumps(
        {
            "cities": sorted(HOTELS_BY_CITY.keys()),
            "currencies": ["EUR", "USD", "GBP", "UAH"],
            "sample_hotels": HOTELS_BY_CITY,
        },
        ensure_ascii=False,
    )


@mcp.resource("travel://policies")
def policies_resource() -> str:
    """Read-only політики бронювань і візові нотатки."""
    return json.dumps(POLICIES, ensure_ascii=False)


@mcp.prompt()
def trip_summary(traveler_name: str, city: str, days: int, tone: str = "professional") -> str:
    """Шаблон відповіді клієнту після підготовки маршруту.

    Args:
        traveler_name: Ім'я мандрівника.
        city: Цільове місто подорожі.
        days: Тривалість поїздки у днях.
        tone: professional | friendly | concise.
    """
    tones = {
        "professional": "Сформулюй чітко і формально",
        "friendly": "Сформулюй тепло і доброзичливо",
        "concise": "Сформулюй дуже стисло без зайвих деталей",
    }
    style = tones.get(tone, tones["professional"])
    return (
        f"{style} підсумок для мандрівника {traveler_name}. "
        f"Місто: {city}, тривалість: {days} дн. Додай 1-2 наступні кроки."
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")

