"""Інструменти агента для домену подорожей + ризикова дія бронювання."""

from __future__ import annotations

import json
import math
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal

from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator


SUPPORTED_CITIES = {"kyiv", "lviv", "odesa", "paris", "rome", "barcelona"}
SUPPORTED_CURRENCIES = {"UAH", "EUR", "USD", "GBP"}

WEATHER_DATA = {
    "kyiv": {"avg_temp_c": 11, "condition": "мінлива хмарність"},
    "lviv": {"avg_temp_c": 9, "condition": "дощ"},
    "odesa": {"avg_temp_c": 14, "condition": "сонячно"},
    "paris": {"avg_temp_c": 13, "condition": "хмарно"},
    "rome": {"avg_temp_c": 18, "condition": "ясно"},
    "barcelona": {"avg_temp_c": 20, "condition": "сонячно"},
}

ATTRACTIONS_DATA = {
    "kyiv": {
        "history": ["Софійський собор", "Києво-Печерська лавра", "Золоті ворота"],
        "museum": ["Національний художній музей", "Музей Ханенків"],
        "food": ["Бессарабський ринок", "Подільські кав'ярні"],
        "nature": ["Ботанічний сад Гришка", "Труханів острів"],
    },
    "lviv": {
        "history": ["Площа Ринок", "Високий Замок", "Латинський собор"],
        "museum": ["Львівська національна галерея мистецтв", "Музей зброї Арсенал"],
        "food": ["Львівські копальні кави", "Краківський ринок"],
        "nature": ["Стрийський парк", "Погулянка"],
    },
    "odesa": {
        "history": ["Потьомкінські сходи", "Одеський оперний театр"],
        "museum": ["Одеський археологічний музей", "Музей західного і східного мистецтва"],
        "food": ["Привоз", "Рибні ресторани біля порту"],
        "nature": ["Траса здоров'я", "Ланжерон"],
    },
    "paris": {
        "history": ["Нотр-Дам", "Версаль", "Тріумфальна арка"],
        "museum": ["Лувр", "Музей Орсе", "Центр Помпіду"],
        "food": ["Маре з бістро", "Ринки Bastille та Aligre"],
        "nature": ["Люксембурзький сад", "Булонський ліс"],
    },
    "rome": {
        "history": ["Колізей", "Форум", "Пантеон"],
        "museum": ["Ватиканські музеї", "Галерея Боргезе"],
        "food": ["Трастевере", "Ринок Campo de' Fiori"],
        "nature": ["Вілла Боргезе", "Аппієва дорога"],
    },
    "barcelona": {
        "history": ["Саграда Фамілія", "Готичний квартал", "Парк Цитаделі"],
        "museum": ["Музей Пікассо", "MNAC"],
        "food": ["La Boqueria", "Тапас-бари El Born"],
        "nature": ["Парк Гуель", "Пляж Barceloneta"],
    },
}

EUR_PER_DAY_BY_COMFORT = {"budget": 65, "standard": 120, "luxury": 260}
FX_RATES_TO_EUR = {"EUR": 1.0, "USD": 0.92, "GBP": 1.16, "UAH": 0.022}

BOOKINGS_FILE = Path(__file__).resolve().parent / "bookings.json"
RISKY_TOOLS = {"book_hotel"}


def _normalize_city(city: str) -> str:
    normalized = city.strip().lower()
    if normalized not in SUPPORTED_CITIES:
        supported = ", ".join(sorted(c.title() for c in SUPPORTED_CITIES))
        raise ValueError(f"Невідоме місто '{city}'. Доступні: {supported}")
    return normalized


class WeatherInput(BaseModel):
    """Параметри запиту короткого прогнозу погоди."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    city: str = Field(description="Назва міста, наприклад Kyiv або Rome.")
    days: int = Field(default=1, description="Кількість днів прогнозу від 1 до 7.")

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        if len(value.strip()) < 2:
            raise ValueError("Назва міста повинна містити щонайменше 2 символи.")
        _normalize_city(value)
        return value.strip()

    @field_validator("days")
    @classmethod
    def validate_days(cls, value: int) -> int:
        if value < 1 or value > 7:
            raise ValueError("days має бути в діапазоні 1..7.")
        return value


class AttractionsInput(BaseModel):
    """Параметри пошуку визначних місць."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    city: str = Field(description="Місто для пошуку місць, наприклад Paris.")
    category: Literal["museum", "nature", "food", "history"] = Field(
        description="Категорія місць: museum, nature, food або history."
    )
    limit: int = Field(default=3, description="Скільки місць повернути, від 1 до 10.")

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        _normalize_city(value)
        return value.strip()

    @field_validator("limit")
    @classmethod
    def validate_limit(cls, value: int) -> int:
        if value < 1 or value > 10:
            raise ValueError("limit має бути в діапазоні 1..10.")
        return value


class CurrencyInput(BaseModel):
    """Параметри конвертації валюти."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    amount: float = Field(description="Сума для конвертації. Має бути > 0.")
    from_currency: str = Field(description="Код валюти-джерела у форматі ISO.")
    to_currency: str = Field(description="Код валюти-цілі у форматі ISO.")

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("amount має бути скінченним числом.")
        if value <= 0:
            raise ValueError("amount має бути > 0.")
        return value

    @field_validator("from_currency", "to_currency")
    @classmethod
    def validate_currency_code(cls, value: str) -> str:
        code = value.strip().upper()
        if len(code) != 3 or not code.isalpha():
            raise ValueError("Код валюти має складатися з 3 латинських літер.")
        if code not in SUPPORTED_CURRENCIES:
            raise ValueError(f"Валюта '{code}' не підтримується: {sorted(SUPPORTED_CURRENCIES)}.")
        return code

    @model_validator(mode="after")
    def validate_different_currencies(self) -> "CurrencyInput":
        if self.from_currency == self.to_currency:
            raise ValueError("from_currency і to_currency не можуть бути однаковими.")
        return self


class BudgetInput(BaseModel):
    """Параметри оцінки бюджету подорожі."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    city: str = Field(description="Місто подорожі, наприклад Barcelona.")
    days: int = Field(description="Тривалість поїздки у днях, від 1 до 30.")
    travelers: int = Field(description="Кількість мандрівників, від 1 до 10.")
    comfort: Literal["budget", "standard", "luxury"] = Field(
        description="Рівень комфорту: budget, standard або luxury."
    )

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        _normalize_city(value)
        return value.strip()

    @field_validator("days")
    @classmethod
    def validate_days(cls, value: int) -> int:
        if value < 1 or value > 30:
            raise ValueError("days має бути в діапазоні 1..30.")
        return value

    @field_validator("travelers")
    @classmethod
    def validate_travelers(cls, value: int) -> int:
        if value < 1 or value > 10:
            raise ValueError("travelers має бути в діапазоні 1..10.")
        return value


class BookHotelInput(BaseModel):
    """Параметри для ризикового інструмента бронювання готелю."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    city: str = Field(description="Місто бронювання, наприклад Paris.")
    hotel_name: str = Field(description="Назва готелю.")
    check_in: str = Field(description="Дата заїзду у форматі YYYY-MM-DD.")
    nights: int = Field(description="Кількість ночей, 1..30.")
    guests: int = Field(description="Кількість гостей, 1..10.")
    total_cost: float = Field(description="Загальна вартість бронювання у EUR, >0.")

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        _normalize_city(value)
        return value.strip()

    @field_validator("hotel_name")
    @classmethod
    def validate_hotel_name(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("Назва готелю має містити щонайменше 3 символи.")
        return value.strip()

    @field_validator("check_in")
    @classmethod
    def validate_check_in(cls, value: str) -> str:
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError as error:
            raise ValueError("check_in має бути у форматі YYYY-MM-DD.") from error
        if parsed < date.today():
            raise ValueError("check_in не може бути в минулому.")
        return value

    @field_validator("nights")
    @classmethod
    def validate_nights(cls, value: int) -> int:
        if value < 1 or value > 30:
            raise ValueError("nights має бути в діапазоні 1..30.")
        return value

    @field_validator("guests")
    @classmethod
    def validate_guests(cls, value: int) -> int:
        if value < 1 or value > 10:
            raise ValueError("guests має бути в діапазоні 1..10.")
        return value

    @field_validator("total_cost")
    @classmethod
    def validate_total_cost(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("total_cost має бути скінченним числом.")
        if value <= 0:
            raise ValueError("total_cost має бути > 0.")
        return value


@tool(args_schema=WeatherInput)
def get_weather(city: str, days: int = 1) -> str:
    """Повернути короткий прогноз погоди для підтримуваного міста."""
    city_key = _normalize_city(city)
    weather = WEATHER_DATA[city_key]
    return (
        f"{city_key.title()}: {weather['avg_temp_c']}°C, {weather['condition']}. "
        f"Орієнтовний прогноз на {days} дн."
    )


@tool(args_schema=AttractionsInput)
def search_attractions(city: str, category: str, limit: int = 3) -> str:
    """Підібрати визначні місця за категорією."""
    city_key = _normalize_city(city)
    matches = ATTRACTIONS_DATA[city_key][category][:limit]
    places = ", ".join(matches)
    return f"Рекомендації для {city_key.title()} ({category}): {places}."


@tool(args_schema=CurrencyInput)
def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Конвертувати суму між підтримуваними валютами."""
    from_code = from_currency.upper()
    to_code = to_currency.upper()
    amount_in_eur = amount * FX_RATES_TO_EUR[from_code]
    converted = amount_in_eur / FX_RATES_TO_EUR[to_code]
    return f"{amount:.2f} {from_code} = {converted:.2f} {to_code}"


@tool(args_schema=BudgetInput)
def estimate_trip_budget(city: str, days: int, travelers: int, comfort: str) -> str:
    """Оцінити базовий бюджет подорожі в EUR."""
    city_key = _normalize_city(city)
    per_day = EUR_PER_DAY_BY_COMFORT[comfort]
    total = per_day * days * travelers
    return (
        f"Орієнтовний бюджет для {city_key.title()}: {total:.2f} EUR "
        f"({travelers} ос., {days} дн., comfort={comfort})."
    )


def _append_booking(booking_record: dict[str, Any]) -> None:
    """Записати факт бронювання у локальний JSON журнал."""
    payload: list[dict[str, Any]] = []
    if BOOKINGS_FILE.exists():
        try:
            payload = json.loads(BOOKINGS_FILE.read_text(encoding="utf-8"))
            if not isinstance(payload, list):
                payload = []
        except (json.JSONDecodeError, OSError):
            payload = []

    payload.append(booking_record)
    BOOKINGS_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


@tool(args_schema=BookHotelInput)
def book_hotel(
    city: str,
    hotel_name: str,
    check_in: str,
    nights: int,
    guests: int,
    total_cost: float,
) -> str:
    """Забронювати готель (ризикова дія, потребує людського підтвердження)."""
    city_key = _normalize_city(city)
    booking_record = {
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "city": city_key.title(),
        "hotel_name": hotel_name.strip(),
        "check_in": check_in,
        "nights": nights,
        "guests": guests,
        "total_cost": round(float(total_cost), 2),
    }
    _append_booking(booking_record)
    return (
        f"Заброньовано: {booking_record['hotel_name']}, {booking_record['city']}, "
        f"{check_in}, {nights} ночей, {guests} гостей, {total_cost:.2f} EUR."
    )


def safe_invoke(tool_obj: BaseTool, args: dict[str, Any]) -> str:
    """Безпечно виконати tool і повернути текстовий результат або помилку."""
    try:
        result = tool_obj.invoke(args)
    except ValidationError as error:
        return f"ValidationError: {error}"
    except Exception as error:  # noqa: BLE001
        return f"ToolError: {error}"
    return str(result)


TOOLS = [
    get_weather,
    search_attractions,
    convert_currency,
    estimate_trip_budget,
    book_hotel,
]
TOOLS_BY_NAME = {tool_obj.name: tool_obj for tool_obj in TOOLS}
