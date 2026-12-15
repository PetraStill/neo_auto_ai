"""FastMCP сервер Travel Planner з навчальними фікстурами."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import StrictFloat

try:
    from .booking_store import validate_booking_fields
except ImportError:  # pragma: no cover - запуск як standalone script
    from booking_store import validate_booking_fields

mcp = FastMCP("travel_server", instructions="Демонстраційні weather/attractions/currency/booking tools.")

WEATHER_BY_CITY = {
    "barcelona": {"temp_c": 19, "condition": "сонячно"},
    "lisbon": {"temp_c": 20, "condition": "вітряно"},
    "paris": {"temp_c": 12, "condition": "хмарно"},
    "rome": {"temp_c": 18, "condition": "ясно"},
    "kyiv": {"temp_c": 8, "condition": "мінлива хмарність"},
    "lviv": {"temp_c": 7, "condition": "дощ"},
    "odesa": {"temp_c": 13, "condition": "сонячно"},
}
ATTRACTIONS = {
    "lisbon": {
        "history": ["Belem Tower", "Jeronimos Monastery", "Alfama", "Sao Jorge Castle"],
        "food": ["Time Out Market", "LX Factory", "Mercado de Campo de Ourique"],
    },
    "barcelona": {
        "history": ["Sagrada Familia", "Gothic Quarter", "Casa Batllo"],
        "food": ["La Boqueria", "El Born tapas bars", "Mercat de Sant Antoni"],
    },
    "paris": {
        "history": ["Louvre Museum", "Notre-Dame Cathedral", "Palace of Versailles", "Arc de Triomphe"],
        "food": ["Le Marais bistros", "Montmartre crêperies", "Saint-Germain brasseries"],
    },
    "rome": {
        "history": ["Colosseum", "Roman Forum", "Pantheon", "Vatican Museums"],
        "food": ["Trastevere trattorias", "Campo de' Fiori market", "Testaccio food tour"],
    },
    "kyiv": {
        "history": ["Kyiv-Pechersk Lavra", "St. Sophia Cathedral", "Golden Gate", "Maidan Nezalezhnosti"],
        "food": ["Bessarabsky Market", "Podil restaurants", "Andriyivskyy Descent cafés"],
    },
    "lviv": {
        "history": ["Lviv High Castle", "Market Square", "Lychakiv Cemetery", "Dominican Cathedral"],
        "food": ["Rynok Square cafés", "Lviv Handmade Chocolate", "Vernissage market"],
    },
    "odesa": {
        "history": ["Potemkin Stairs", "Opera House", "Odesa Catacombs", "Primorsky Boulevard"],
        "food": ["Privoz Market", "Moldavanka restaurants", "Black Sea seafood"],
    },
}
EUR_RATE = {
    "EUR": 1.0,
    "USD": 0.92,
    "GBP": 1.16,
    "UAH": 0.022,
}


def tool_result(payload: Any) -> str:
    if isinstance(payload, dict) and "error" in payload:
        raise ToolError(json.dumps(payload, ensure_ascii=False))
    return json.dumps(payload, ensure_ascii=False)


def weather_lookup_payload(city: str, travel_date: str) -> dict[str, Any]:
    try:
        date.fromisoformat(travel_date)
    except ValueError:
        return {"error": "Дата має бути коректною (YYYY-MM-DD)."}
    weather = WEATHER_BY_CITY.get(city.strip().lower())
    if weather is None:
        return {"error": "Місто не підтримується у фікстурі."}
    return {
        "city": city.title(),
        "date": travel_date,
        "temperature_c": weather["temp_c"],
        "condition": weather["condition"],
    }


def attraction_search_payload(city: str, category: str) -> dict[str, Any]:
    places = ATTRACTIONS.get(city.strip().lower(), {}).get(category.strip().lower(), [])
    if not places:
        return {"error": "Для пари місто/категорія немає результатів."}
    return {"city": city.title(), "category": category, "places": places[:3]}


def currency_convert_payload(amount: float, from_currency: str, to_currency: str) -> dict[str, Any]:
    if type(amount) is bool:
        return {"error": "Сума не може бути булевим значенням."}
    source = from_currency.strip().upper()
    target = to_currency.strip().upper()
    if source not in EUR_RATE or target not in EUR_RATE:
        return {"error": "Непідтримувана валюта."}
    if source == target or not 0 < amount <= 1_000_000:
        return {"error": "Потрібні різні валюти й додатна сума до 1 000 000."}
    eur_amount = amount * EUR_RATE[source]
    converted = eur_amount / EUR_RATE[target]
    return {
        "amount": round(amount, 2),
        "from_currency": source,
        "to_currency": target,
        "converted_amount": round(converted, 2),
    }


def booking_confirm_payload(hotel: str, dates: str, total_cost: float, currency: str) -> dict[str, Any]:
    # Публічний MCP tool не виконує запис, а лише повертає заявку на погодження.
    valid, reason = validate_booking_fields(hotel, dates, total_cost, currency)
    if not valid:
        return {"error": reason}
    return {
        "status": "pending_human_approval",
        "hotel": hotel.strip(),
        "dates": dates,
        "total_cost": round(float(total_cost), 2),
        "currency": currency,
    }


@mcp.tool()
def weather_lookup(city: str, date: str) -> str:
    return tool_result(weather_lookup_payload(city, date))


@mcp.tool()
def attraction_search(city: str, category: str) -> str:
    return tool_result(attraction_search_payload(city, category))


@mcp.tool()
def currency_convert(amount: StrictFloat, from_currency: str, to_currency: str) -> str:
    return tool_result(currency_convert_payload(amount, from_currency, to_currency))


@mcp.tool()
def booking_confirm(hotel: str, dates: str, total_cost: StrictFloat, currency: str) -> str:
    return tool_result(booking_confirm_payload(hotel, dates, total_cost, currency))


if __name__ == "__main__":
    mcp.run(transport="stdio")

