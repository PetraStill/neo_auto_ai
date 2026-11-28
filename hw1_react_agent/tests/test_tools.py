"""Unit-тести для tools.py."""

import math

import pytest
from pydantic import ValidationError

from tools import (
    AttractionsInput,
    BudgetInput,
    CurrencyInput,
    WeatherInput,
    convert_currency,
    estimate_trip_budget,
    get_weather,
    search_attractions,
)


def test_weather_valid_invoke():
    result = get_weather.invoke({"city": "Kyiv", "days": 3})
    assert "Kyiv" in result
    assert "3 дн." in result


def test_weather_invalid_city():
    with pytest.raises(ValidationError, match="Назва міста повинна містити"):
        WeatherInput(city=" ", days=2)


def test_weather_invalid_days():
    with pytest.raises(ValidationError, match="days має бути в діапазоні 1..7"):
        WeatherInput(city="Kyiv", days=14)


def test_attractions_valid_invoke():
    result = search_attractions.invoke({"city": "Paris", "category": "museum", "limit": 2})
    assert "Paris" in result
    assert "museum" in result


def test_attractions_invalid_limit():
    with pytest.raises(ValidationError, match="limit має бути в діапазоні 1..10"):
        AttractionsInput(city="Paris", category="museum", limit=0)


def test_attractions_invalid_city():
    with pytest.raises(ValidationError, match="Невідоме місто"):
        AttractionsInput(city="Atlantis", category="history", limit=2)


def test_currency_valid_invoke():
    result = convert_currency.invoke(
        {"amount": 500, "from_currency": "EUR", "to_currency": "UAH"}
    )
    assert "EUR" in result
    assert "UAH" in result


def test_currency_invalid_amount():
    with pytest.raises(ValidationError, match="amount має бути > 0"):
        CurrencyInput(amount=0, from_currency="EUR", to_currency="UAH")


def test_currency_rejects_nan():
    with pytest.raises(ValidationError, match="скінченним числом"):
        CurrencyInput(amount=math.nan, from_currency="EUR", to_currency="UAH")


def test_currency_rejects_infinity():
    with pytest.raises(ValidationError, match="скінченним числом"):
        CurrencyInput(amount=math.inf, from_currency="EUR", to_currency="UAH")


def test_currency_invalid_code():
    with pytest.raises(ValidationError, match="3 латинських літер"):
        CurrencyInput(amount=50, from_currency="EU", to_currency="UAH")


def test_currency_same_codes():
    with pytest.raises(ValidationError, match="не можуть бути однаковими"):
        CurrencyInput(amount=50, from_currency="EUR", to_currency="EUR")


def test_budget_valid_invoke():
    result = estimate_trip_budget.invoke(
        {"city": "Barcelona", "days": 3, "travelers": 2, "comfort": "standard"}
    )
    assert "Barcelona" in result
    assert "720.00 EUR" in result


def test_budget_invalid_days():
    with pytest.raises(ValidationError, match="days має бути в діапазоні 1..30"):
        BudgetInput(city="Rome", days=0, travelers=2, comfort="budget")


def test_budget_invalid_travelers():
    with pytest.raises(ValidationError, match="travelers має бути в діапазоні 1..10"):
        BudgetInput(city="Rome", days=2, travelers=11, comfort="budget")


def test_schema_has_descriptions():
    schema = WeatherInput.model_json_schema()
    assert "description" in schema["properties"]["city"]
    assert "description" in schema["properties"]["days"]
