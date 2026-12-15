"""Tool guardrail: allowlist, argument validation, role budget."""

from __future__ import annotations

from datetime import date
import re
from threading import Lock
from typing import Any

from .booking_store import CURRENCIES, validate_booking_fields

MAX_TOOL_CALLS_PER_AGENT = 15
SUPPORTED_CITIES = {"kyiv", "lviv", "odesa", "paris", "rome", "barcelona", "lisbon"}
SUPPORTED_CURRENCIES = CURRENCIES
TOOL_PERMISSIONS = {
    "supervisor": frozenset(),
    "research_agent": frozenset({"weather_lookup", "attraction_search"}),
    "budget_agent": frozenset({"currency_convert"}),
    "booking_agent": frozenset({"booking_confirm"}),
}
TOOL_FIELDS = {
    "weather_lookup": {"city", "date"},
    "attraction_search": {"city", "category"},
    "currency_convert": {"amount", "from_currency", "to_currency"},
    "booking_confirm": {"hotel", "dates", "total_cost", "currency"},
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ToolGuardrail:
    """Окремий екземпляр на один запуск, щоб бюджет був локальним."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = {}
        self._lock = Lock()

    def authorize(self, agent_name: str, tool_name: str, args: dict[str, Any]) -> tuple[bool, str]:
        if tool_name not in TOOL_PERMISSIONS.get(agent_name, ()):
            return False, "Операція недоступна цій ролі."
        if not isinstance(args, dict) or set(args) != TOOL_FIELDS[tool_name]:
            return False, "Аргументи не відповідають контракту."

        validator = getattr(self, f"_validate_{tool_name}", None)
        if validator is None:
            return False, "Невідомий інструмент."
        ok, message = validator(args)
        if not ok:
            return False, message

        with self._lock:
            count = self._counts.get(agent_name, 0)
            if count >= MAX_TOOL_CALLS_PER_AGENT:
                return False, "Вичерпано бюджет викликів ролі."
            self._counts[agent_name] = count + 1
        return True, "Дозволено."

    def _validate_weather_lookup(self, args: dict[str, Any]) -> tuple[bool, str]:
        city = str(args["city"]).strip().lower()
        if city not in SUPPORTED_CITIES:
            return False, "Непідтримуване місто."
        if not isinstance(args["date"], str) or not DATE_RE.fullmatch(args["date"]):
            return False, "Дата має бути YYYY-MM-DD."
        try:
            date.fromisoformat(args["date"])
        except ValueError:
            return False, "Дата має бути коректною календарною датою."
        return True, "OK"

    def _validate_attraction_search(self, args: dict[str, Any]) -> tuple[bool, str]:
        city = str(args["city"]).strip().lower()
        if city not in SUPPORTED_CITIES:
            return False, "Непідтримуване місто."
        if str(args["category"]).strip().lower() not in {"history", "food"}:
            return False, "Підтримуються категорії history або food."
        return True, "OK"

    def _validate_currency_convert(self, args: dict[str, Any]) -> tuple[bool, str]:
        if type(args["amount"]) is bool:
            return False, "amount не може бути булевим значенням."
        try:
            amount = float(args["amount"])
        except (ValueError, TypeError):
            return False, "amount має бути числом."
        if not 0 < amount <= 1_000_000:
            return False, "amount поза допустимими межами."
        source = str(args["from_currency"]).strip().upper()
        target = str(args["to_currency"]).strip().upper()
        if source not in SUPPORTED_CURRENCIES or target not in SUPPORTED_CURRENCIES:
            return False, "Непідтримувана валюта."
        if source == target:
            return False, "Валюти мають бути різними."
        return True, "OK"

    def _validate_booking_confirm(self, args: dict[str, Any]) -> tuple[bool, str]:
        return validate_booking_fields(**args)
