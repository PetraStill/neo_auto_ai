"""Доменні інструменти Travel Planner з JSON-відповідями."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from langchain_core.tools import tool
from pydantic import ValidationError

from .fallback import BACKUP_EUR_RATE, CLIMATE_NORMALS
from .schemas import (
    AttractionInput,
    BookingInput,
    BudgetInput,
    CurrencyInput,
    DistanceInput,
    WeatherInput,
)

BOOKINGS_FILE = Path(__file__).resolve().parent / "bookings.json"
RISKY_TOOLS = {"booking_confirm"}

WEATHER_BY_CITY = {
    "barcelona": {"temp_c": 19, "condition": "сонячно"},
    "lisbon": {"temp_c": 20, "condition": "вітряно"},
    "paris": {"temp_c": 12, "condition": "хмарно"},
    "rome": {"temp_c": 18, "condition": "ясно"},
    "kyiv": {"temp_c": 8, "condition": "мінлива хмарність"},
    "lviv": {"temp_c": 7, "condition": "дощ"},
    "odesa": {"temp_c": 13, "condition": "сонячно"},
}

EUR_RATE = {
    "EUR": 1.0,
    "USD": 0.92,
    "GBP": 1.16,
    "UAH": 0.022,
}

ATTRACTIONS = {
    "barcelona": {
        "museum": ["Музей Пікассо", "MNAC", "MACBA", "CosmoCaixa", "Moco Museum"],
        "nature": ["Парк Гуель", "Montjuic", "Пляж Barceloneta", "Ciutadella", "Bunkers del Carmel"],
        "food": ["La Boqueria", "El Born тапас-бари", "Mercat de Sant Antoni"],
        "history": ["Саграда Фамілія", "Готичний квартал", "Casa Batllo"],
    },
    "lisbon": {
        "museum": ["Calouste Gulbenkian", "MAAT", "Museu do Fado", "Museu Nacional do Azulejo"],
        "nature": ["Miradouro da Senhora do Monte", "Parque Eduardo VII", "Jardim da Estrela"],
        "food": ["Time Out Market", "LX Factory", "Mercado de Campo de Ourique"],
        "history": ["Belem Tower", "Jeronimos Monastery", "Alfama", "Sao Jorge Castle"],
    },
    "paris": {"museum": ["Лувр", "Музей Орсе", "Центр Помпіду"]},
    "rome": {"museum": ["Ватиканські музеї", "Галерея Боргезе"]},
    "kyiv": {"museum": ["Музей Ханенків", "Національний художній музей"]},
    "lviv": {"museum": ["Львівська національна галерея", "Арсенал"]},
    "odesa": {"museum": ["Археологічний музей", "Музей західного і східного мистецтва"]},
}

DISTANCE_KM = {
    ("kyiv", "barcelona"): 2390,
    ("kyiv", "lisbon"): 3360,
    ("lviv", "barcelona"): 2080,
    ("paris", "barcelona"): 1035,
    ("rome", "barcelona"): 859,
    ("barcelona", "lisbon"): 1005,
}


def _json_success(data: Any) -> str:
    return json.dumps({"status": "ok", "data": data}, ensure_ascii=False)


def _json_error(error_text: str) -> str:
    return json.dumps({"status": "error", "error": error_text}, ensure_ascii=False)


def _safe_tool_call(func: Callable[..., dict[str, Any]], **kwargs: Any) -> str:
    try:
        payload = func(**kwargs)
        return _json_success(payload)
    except ValidationError as error:
        return _json_error(f"ValidationError: {error}")
    except Exception as error:  # noqa: BLE001
        return _json_error(f"ToolError: {error}")


def _handle_validation_error(error: ValidationError | Exception) -> str:
    """Перетворити помилки валідації LangChain на стандартизований JSON."""
    return _json_error(f"ValidationError: {error}")


def _read_bookings() -> list[dict[str, Any]]:
    if not BOOKINGS_FILE.exists():
        return []
    try:
        content = json.loads(BOOKINGS_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    return content if isinstance(content, list) else []


def _write_bookings(bookings: list[dict[str, Any]]) -> None:
    BOOKINGS_FILE.write_text(json.dumps(bookings, ensure_ascii=False, indent=2), encoding="utf-8")


@tool(args_schema=WeatherInput)
def weather_lookup(city: str, date: str) -> str:
    """Повертає прогноз погоди для міста на дату (mock)."""

    def _impl(city: str, date: str) -> dict[str, Any]:
        city_weather = WEATHER_BY_CITY.get(city)
        source = "primary"
        if city_weather is None:
            city_weather = CLIMATE_NORMALS[city]
            source = "fallback"
        return {
            "city": city.title(),
            "date": date,
            "temperature_c": city_weather["temp_c"],
            "condition": city_weather["condition"],
            "source": source,
        }

    return _safe_tool_call(_impl, city=city, date=date)


@tool(args_schema=CurrencyInput)
def currency_converter(amount: float, from_currency: str, to_currency: str) -> str:
    """Конвертація валют між підтримуваними ISO-кодами."""

    def _impl(amount: float, from_currency: str, to_currency: str) -> dict[str, Any]:
        source = "primary"
        rates = EUR_RATE
        if from_currency not in EUR_RATE or to_currency not in EUR_RATE:
            rates = BACKUP_EUR_RATE
            source = "fallback"
        eur_amount = amount * rates[from_currency]
        converted = eur_amount / rates[to_currency]
        return {
            "amount": round(amount, 2),
            "from_currency": from_currency,
            "to_currency": to_currency,
            "converted_amount": round(converted, 2),
            "source": source,
        }

    return _safe_tool_call(
        _impl,
        amount=amount,
        from_currency=from_currency,
        to_currency=to_currency,
    )


@tool(args_schema=AttractionInput)
def attraction_search(city: str, category: str) -> str:
    """Пошук визначних місць за містом і категорією (mock)."""

    def _impl(city: str, category: str) -> dict[str, Any]:
        places = ATTRACTIONS.get(city, {}).get(category, [])
        if not places:
            raise ValueError(f"Немає даних для category={category} у місті {city}.")
        return {"city": city.title(), "category": category, "places": places[:5], "count": min(5, len(places))}

    return _safe_tool_call(_impl, city=city, category=category)


@tool(args_schema=BudgetInput)
def budget_calculator(items: list[dict[str, Any]], currency: str) -> str:
    """Підрахунок сумарного бюджету за списком витрат."""

    def _impl(items: list[dict[str, Any]], currency: str) -> dict[str, Any]:
        validated = BudgetInput(items=items, currency=currency)
        total = sum(item.cost for item in validated.items)
        return {
            "items_count": len(validated.items),
            "total": round(total, 2),
            "currency": validated.currency,
        }

    return _safe_tool_call(_impl, items=items, currency=currency)


@tool(args_schema=DistanceInput)
def distance_calculator(origin: str, destination: str) -> str:
    """Повертає відстань між містами в кілометрах (mock)."""

    def _impl(origin: str, destination: str) -> dict[str, Any]:
        key = (origin, destination)
        reverse = (destination, origin)
        if key in DISTANCE_KM:
            km = DISTANCE_KM[key]
        elif reverse in DISTANCE_KM:
            km = DISTANCE_KM[reverse]
        else:
            raise ValueError(f"Відстань для пари {origin}-{destination} не знайдено.")
        return {"origin": origin.title(), "destination": destination.title(), "distance_km": km}

    return _safe_tool_call(_impl, origin=origin, destination=destination)


@tool(args_schema=BookingInput)
def booking_confirm(hotel: str, dates: str, total_cost: float) -> str:
    """Підтвердження бронювання готелю (ризикова дія для HITL)."""

    def _impl(hotel: str, dates: str, total_cost: float) -> dict[str, Any]:
        bookings = _read_bookings()
        for existing in bookings:
            if (
                existing.get("hotel") == hotel
                and existing.get("dates") == dates
                and round(float(existing.get("total_cost", 0.0)), 2) == round(total_cost, 2)
            ):
                return {
                    **existing,
                    "status": "confirmed",
                    "idempotent": True,
                }
        booking = {
            "id": f"BK-{len(bookings)+1:04d}",
            "hotel": hotel,
            "dates": dates,
            "total_cost": round(total_cost, 2),
            "created_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "status": "confirmed",
        }
        bookings.append(booking)
        _write_bookings(bookings)
        return booking

    return _safe_tool_call(_impl, hotel=hotel, dates=dates, total_cost=total_cost)


TOOLS = [
    weather_lookup,
    currency_converter,
    attraction_search,
    budget_calculator,
    distance_calculator,
    booking_confirm,
]
TOOLS_BY_NAME = {tool_obj.name: tool_obj for tool_obj in TOOLS}

# У поточній версії langchain-core параметр не задається в декораторі.
for _tool_obj in TOOLS:
    _tool_obj.handle_validation_error = _handle_validation_error

