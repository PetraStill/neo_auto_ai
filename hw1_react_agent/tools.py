"""Інструменти ReAct-агента для домену подорожей.

Кожен інструмент має Pydantic v2-схему вхідних параметрів.
Ці схеми використовуються і для валідації, і для підказок LLM під час вибору tool.
"""

from __future__ import annotations

import math
from typing import Literal

from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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


def _normalize_city(city: str) -> str:
    normalized = city.strip().lower()
    if normalized not in SUPPORTED_CITIES:
        raise ValueError(
            f"Невідоме місто '{city}'. Доступні: {', '.join(sorted(c.title() for c in SUPPORTED_CITIES))}"
        )
    return normalized


class WeatherInput(BaseModel):
    """Параметри запиту короткого прогнозу погоди."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    city: str = Field(description="Назва міста, наприклад 'Kyiv' або 'Rome'.")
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

    city: str = Field(description="Місто для пошуку місць, наприклад 'Paris'.")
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

    amount: float = Field(description="Сума для конвертації. Має бути більшою за 0.")
    from_currency: str = Field(description="Код валюти-джерела у форматі ISO, наприклад EUR.")
    to_currency: str = Field(description="Код валюти-цілі у форматі ISO, наприклад UAH.")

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

    city: str = Field(description="Місто подорожі, наприклад 'Barcelona'.")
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


@tool(args_schema=WeatherInput)
def get_weather(city: str, days: int = 1) -> str:
    """Повернути короткий прогноз погоди.

    Коли використовувати:
        - коли користувач питає про температуру або погодні умови;
        - коли потрібно врахувати погоду в подальших рекомендаціях.

    Приклад:
        get_weather(city="Rome", days=3)
    """

    city_key = _normalize_city(city)
    weather = WEATHER_DATA[city_key]
    return (
        f"{city_key.title()}: {weather['avg_temp_c']}°C, {weather['condition']}. "
        f"Орієнтовний прогноз на {days} дн."
    )


@tool(args_schema=AttractionsInput)
def search_attractions(city: str, category: str, limit: int = 3) -> str:
    """Підібрати визначні місця за категорією.

    Коли використовувати:
        - коли користувач просить ідеї, що відвідати у місті;
        - коли потрібно скласти план активностей за інтересами.

    Приклад:
        search_attractions(city="Paris", category="museum", limit=2)
    """

    city_key = _normalize_city(city)
    matches = ATTRACTIONS_DATA[city_key][category][:limit]
    places = ", ".join(matches)
    return f"Рекомендації для {city_key.title()} ({category}): {places}."


@tool(args_schema=CurrencyInput)
def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Конвертувати суму між підтримуваними валютами.

    Коли використовувати:
        - коли користувач хоче оцінити витрати у своїй валюті;
        - коли потрібно порівняти бюджети в різних валютах.

    Приклад:
        convert_currency(amount=500, from_currency="EUR", to_currency="UAH")
    """

    from_code = from_currency.upper()
    to_code = to_currency.upper()
    amount_in_eur = amount * FX_RATES_TO_EUR[from_code]
    converted = amount_in_eur / FX_RATES_TO_EUR[to_code]
    return f"{amount:.2f} {from_code} = {converted:.2f} {to_code}"


@tool(args_schema=BudgetInput)
def estimate_trip_budget(city: str, days: int, travelers: int, comfort: str) -> str:
    """Оцінити базовий бюджет поїздки в EUR.

    Коли використовувати:
        - коли потрібна швидка оцінка витрат перед плануванням подорожі;
        - коли треба порівняти варіанти за рівнем комфорту.

    Приклад:
        estimate_trip_budget(city="Barcelona", days=3, travelers=2, comfort="standard")
    """

    city_key = _normalize_city(city)
    per_day = EUR_PER_DAY_BY_COMFORT[comfort]
    total = per_day * days * travelers
    return (
        f"Орієнтовний бюджет для {city_key.title()}: {total:.2f} EUR "
        f"({travelers} ос., {days} дн., comfort={comfort})."
    )


TOOLS = [get_weather, search_attractions, convert_currency, estimate_trip_budget]
