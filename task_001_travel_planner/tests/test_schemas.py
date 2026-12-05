from __future__ import annotations

from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from task_001_travel_planner.schemas import (
    AttractionInput,
    BookingInput,
    BudgetInput,
    CurrencyInput,
    DistanceInput,
    WeatherInput,
)


def _future(days: int = 1) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def test_weather_valid():
    obj = WeatherInput(city="Barcelona", date=_future(1))
    assert obj.city == "barcelona"


def test_weather_valid_ua_city_alias():
    obj = WeatherInput(city="Лісабон", date=_future(1))
    assert obj.city == "lisbon"


def test_weather_invalid_city():
    with pytest.raises(ValidationError):
        WeatherInput(city="Berlin", date=_future(1))


def test_weather_date_too_far():
    with pytest.raises(ValidationError):
        WeatherInput(city="Barcelona", date=_future(30))


def test_currency_valid():
    obj = CurrencyInput(amount=100.0, from_currency="EUR", to_currency="UAH")
    assert obj.to_currency == "UAH"


def test_currency_same_codes_invalid():
    with pytest.raises(ValidationError):
        CurrencyInput(amount=10.0, from_currency="EUR", to_currency="EUR")


def test_attraction_invalid_category():
    with pytest.raises(ValidationError):
        AttractionInput(city="Barcelona", category="sport")


def test_budget_valid():
    obj = BudgetInput(
        items=[{"name": "hotel", "cost": 200.0}, {"name": "food", "cost": 100.0}],
        currency="UAH",
    )
    assert len(obj.items) == 2
    assert obj.currency == "UAH"


def test_budget_negative_cost_invalid():
    with pytest.raises(ValidationError):
        BudgetInput(items=[{"name": "hotel", "cost": -1.0}], currency="EUR")


def test_distance_same_city_invalid():
    with pytest.raises(ValidationError):
        DistanceInput(origin="Kyiv", destination="Kyiv")


def test_booking_valid():
    start = _future(2)
    end = _future(5)
    obj = BookingInput(hotel="Hotel Sol", dates=f"{start}/{end}", total_cost=300.0)
    assert obj.total_cost == 300.0


def test_booking_invalid_range():
    start = _future(5)
    end = _future(2)
    with pytest.raises(ValidationError):
        BookingInput(hotel="Hotel Sol", dates=f"{start}/{end}", total_cost=300.0)

