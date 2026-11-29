from __future__ import annotations

import json
from datetime import date, timedelta

from hw2_plan_execute import tools


def _future_date(days: int = 20) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def test_get_weather_success() -> None:
    result = tools.get_weather.invoke({"city": "Rome", "days": 2})
    assert "Rome" in result
    assert "2 дн" in result


def test_convert_currency_validation_error() -> None:
    result = tools.safe_invoke(
        tools.convert_currency,
        {"amount": 500, "from_currency": "EUR", "to_currency": "EUR"},
    )
    assert "ValidationError" in result


def test_book_hotel_writes_journal(tmp_path, monkeypatch) -> None:
    journal_file = tmp_path / "bookings.json"
    monkeypatch.setattr(tools, "BOOKINGS_FILE", journal_file)

    result = tools.book_hotel.invoke(
        {
            "city": "Paris",
            "hotel_name": "Hotel Lumiere",
            "check_in": _future_date(),
            "nights": 3,
            "guests": 2,
            "total_cost": 450.0,
        }
    )
    assert "Заброньовано" in result
    payload = json.loads(journal_file.read_text(encoding="utf-8"))
    assert len(payload) == 1
    assert payload[0]["hotel_name"] == "Hotel Lumiere"


def test_book_hotel_rejects_past_date() -> None:
    old_date = (date.today() - timedelta(days=2)).isoformat()
    result = tools.safe_invoke(
        tools.book_hotel,
        {
            "city": "Paris",
            "hotel_name": "Hotel Test",
            "check_in": old_date,
            "nights": 2,
            "guests": 1,
            "total_cost": 100.0,
        },
    )
    assert "ValidationError" in result
