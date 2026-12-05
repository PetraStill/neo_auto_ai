from __future__ import annotations

import json
from datetime import date, timedelta

from task_001_travel_planner.knowledge import search_knowledge
from task_001_travel_planner import tools as tools_module
from task_001_travel_planner.tools import (
    attraction_search,
    booking_confirm,
    budget_calculator,
    currency_converter,
    distance_calculator,
    weather_lookup,
)


def _future(days: int = 1) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def test_weather_lookup_ok():
    raw = weather_lookup.invoke({"city": "barcelona", "date": _future(1)})
    payload = json.loads(raw)
    assert payload["status"] == "ok"
    assert payload["data"]["city"] == "Barcelona"


def test_weather_lookup_ua_city_alias_ok():
    raw = weather_lookup.invoke({"city": "Лісабон", "date": _future(1)})
    payload = json.loads(raw)
    assert payload["status"] == "ok"
    assert payload["data"]["city"] == "Lisbon"


def test_currency_converter_ok():
    raw = currency_converter.invoke({"amount": 100.0, "from_currency": "EUR", "to_currency": "UAH"})
    payload = json.loads(raw)
    assert payload["status"] == "ok"
    assert payload["data"]["converted_amount"] > 0


def test_budget_calculator_ok():
    raw = budget_calculator.invoke(
        {"items": [{"name": "hotel", "cost": 100.0}, {"name": "food", "cost": 40.0}], "currency": "UAH"}
    )
    payload = json.loads(raw)
    assert payload["status"] == "ok"
    assert payload["data"]["total"] == 140.0
    assert payload["data"]["currency"] == "UAH"


def test_distance_calculator_error():
    raw = distance_calculator.invoke({"origin": "kyiv", "destination": "odesa"})
    payload = json.loads(raw)
    assert payload["status"] == "error"


def test_attraction_search_ok():
    raw = attraction_search.invoke({"city": "barcelona", "category": "museum"})
    payload = json.loads(raw)
    assert payload["status"] == "ok"
    assert payload["data"]["count"] >= 1


def test_booking_confirm_ok():
    start = _future(2)
    end = _future(4)
    raw = booking_confirm.invoke({"hotel": "Hotel Sol", "dates": f"{start}/{end}", "total_cost": 350.0})
    payload = json.loads(raw)
    assert payload["status"] == "ok"
    assert payload["data"]["status"] == "confirmed"


def test_booking_confirm_idempotent(tmp_path, monkeypatch):
    bookings_file = tmp_path / "bookings.json"
    monkeypatch.setattr(tools_module, "BOOKINGS_FILE", bookings_file)
    start = _future(3)
    end = _future(5)
    first = json.loads(booking_confirm.invoke({"hotel": "Hotel Sol", "dates": f"{start}/{end}", "total_cost": 400.0}))
    second = json.loads(booking_confirm.invoke({"hotel": "Hotel Sol", "dates": f"{start}/{end}", "total_cost": 400.0}))
    assert first["status"] == "ok"
    assert second["status"] == "ok"
    assert second["data"].get("idempotent") is True
    stored = json.loads(bookings_file.read_text(encoding="utf-8"))
    assert len(stored) == 1


def test_validation_error_is_json():
    raw = weather_lookup.invoke({"city": "berlin", "date": _future(1)})
    payload = json.loads(raw)
    assert payload["status"] == "error"
    assert "ValidationError" in payload["error"]


def test_search_knowledge_ok():
    raw = search_knowledge.invoke({"query": "ETIAS та візові правила", "k": 2})
    payload = json.loads(raw)
    assert payload["status"] == "ok"
    assert len(payload["data"]["matches"]) == 2


def test_search_knowledge_validation_error_is_json():
    raw = search_knowledge.invoke({"query": "ETIAS", "k": 0})
    payload = json.loads(raw)
    assert payload["status"] == "error"
    assert "ValidationError" in payload["error"]

