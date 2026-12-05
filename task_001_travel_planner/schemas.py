"""Pydantic v2-схеми для інструментів Travel Planner."""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SUPPORTED_CITIES = {"kyiv", "lviv", "odesa", "paris", "rome", "barcelona", "lisbon"}
SUPPORTED_CURRENCIES = {"UAH", "EUR", "USD", "GBP"}
CITY_ALIASES = {
    "kyiv": "kyiv",
    "київ": "kyiv",
    "киев": "kyiv",
    "kiev": "kyiv",
    "lviv": "lviv",
    "львів": "lviv",
    "львов": "lviv",
    "odesa": "odesa",
    "одеса": "odesa",
    "одесса": "odesa",
    "paris": "paris",
    "париж": "paris",
    "rome": "rome",
    "рим": "rome",
    "barcelona": "barcelona",
    "барселона": "barcelona",
    "lisbon": "lisbon",
    "лісабон": "lisbon",
    "лисабон": "lisbon",
}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def normalize_city(value: str) -> str:
    raw = value.strip().lower()
    city = CITY_ALIASES.get(raw, raw)
    if city not in SUPPORTED_CITIES:
        raise ValueError(f"Непідтримуване місто: {value}")
    return city


class WeatherInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    city: str = Field(description="Назва міста.")
    date: str = Field(description="Дата прогнозу у форматі YYYY-MM-DD.")

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        return normalize_city(value)

    @field_validator("date")
    @classmethod
    def validate_date(cls, value: str) -> str:
        if not DATE_RE.match(value):
            raise ValueError("Дата має бути у форматі YYYY-MM-DD.")
        parsed = datetime.strptime(value, "%Y-%m-%d").date()
        today = date.today()
        if parsed < today:
            raise ValueError("Дата не може бути в минулому.")
        if (parsed - today).days > 14:
            raise ValueError("Дата прогнозу має бути не далі ніж на 14 днів.")
        return value


class CurrencyInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    amount: float = Field(gt=0, description="Сума для конвертації.")
    from_currency: str = Field(description="Код валюти-джерела (ISO).")
    to_currency: str = Field(description="Код валюти-цілі (ISO).")

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Сума має бути скінченним числом.")
        return value

    @field_validator("from_currency", "to_currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        code = value.strip().upper()
        if code not in SUPPORTED_CURRENCIES:
            raise ValueError(f"Непідтримувана валюта: {code}")
        return code

    @model_validator(mode="after")
    def validate_distinct(self) -> "CurrencyInput":
        if self.from_currency == self.to_currency:
            raise ValueError("Валюта джерела і цілі має відрізнятися.")
        return self


class AttractionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    city: str = Field(description="Місто для пошуку.")
    category: Literal["museum", "nature", "food", "history"] = Field(
        description="Категорія місць."
    )

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        return normalize_city(value)


class BudgetItem(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    name: str = Field(min_length=2, max_length=80)
    cost: float = Field(ge=0)

    @field_validator("cost")
    @classmethod
    def validate_cost(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Вартість має бути скінченним числом.")
        return value


class BudgetInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    items: list[BudgetItem] = Field(min_length=1, max_length=50)
    currency: str = Field(description="Валюта сум в items (ISO), наприклад UAH або EUR.")

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        code = value.strip().upper()
        if code not in SUPPORTED_CURRENCIES:
            raise ValueError(f"Непідтримувана валюта: {code}")
        return code


class DistanceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    origin: str = Field(description="Місто відправлення.")
    destination: str = Field(description="Місто призначення.")

    @field_validator("origin", "destination")
    @classmethod
    def validate_city(cls, value: str) -> str:
        return normalize_city(value)

    @model_validator(mode="after")
    def validate_not_same(self) -> "DistanceInput":
        if self.origin == self.destination:
            raise ValueError("origin і destination мають бути різними містами.")
        return self


class BookingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    hotel: str = Field(min_length=2, max_length=120)
    dates: str = Field(description="Діапазон у форматі YYYY-MM-DD/YYYY-MM-DD.")
    total_cost: float = Field(gt=0)

    @field_validator("total_cost")
    @classmethod
    def validate_total_cost(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("total_cost має бути скінченним числом.")
        return value

    @field_validator("dates")
    @classmethod
    def validate_dates(cls, value: str) -> str:
        parts = value.split("/")
        if len(parts) != 2:
            raise ValueError("dates має бути у форматі YYYY-MM-DD/YYYY-MM-DD.")
        try:
            check_in = datetime.strptime(parts[0], "%Y-%m-%d").date()
            check_out = datetime.strptime(parts[1], "%Y-%m-%d").date()
        except ValueError as error:
            raise ValueError("Невірний формат дат.") from error
        if check_in < date.today():
            raise ValueError("check_in не може бути в минулому.")
        if check_out <= check_in:
            raise ValueError("check_out має бути пізніше за check_in.")
        return value


class KnowledgeInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=3, max_length=250)
    k: int = Field(default=3, ge=1, le=5)

