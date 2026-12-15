"""Параметри подорожі та контракти обов'язкових результатів MCP."""

from datetime import date, timedelta
import math
import re
from typing import Literal

from pydantic import BaseModel, Field

Currency = Literal["EUR", "USD", "GBP", "UAH"]
BOOKING_REQUEST = re.compile(r"\b(?:заброн\w*|броню\w*|book(?:ing)?)\b", re.IGNORECASE)
NO_BOOKING = re.compile(
    r"\b(?:без\s+брон\w*|не\s+(?:(?:треба|потрібно|потрібне|варто|слід|планую)\s+)?(?:за)?брон\w*"
    r"|(?:no|without)\s+(?:a\s+)?(?:hotel\s+)?booking"
    r"|(?:do\s+not|don['’]t|not|never)\s+(?:book|booking))\b",
    re.IGNORECASE,
)
DATE_RANGE = re.compile(r"(\d{4}-\d{2}-\d{2})\s*[/–—]\s*(\d{4}-\d{2}-\d{2})")
CHECKOUT = re.compile(
    r"\b(?:виїзд\w*|виселенн\w*|від['’]їзд\w*|до|check[- ]?out|depart\w*|until|to)"
    r"\s*(?:[:=]\s*|(?:on|на)\s+)?(\d{4}-\d{2}-\d{2})\b", re.IGNORECASE,
)


def booking_is_negated(query: str) -> bool:
    return bool(NO_BOOKING.search(query))


CITY_ALIASES = {
    "lisbon": "lisbon",
    "лісабон": "lisbon",
    "barcelona": "barcelona",
    "барселона": "barcelona",
    "paris": "paris",
    "париж": "paris",
    "rome": "rome",
    "рим": "rome",
    "kyiv": "kyiv",
    "київ": "kyiv",
    "lviv": "lviv",
    "львів": "lviv",
    "odesa": "odesa",
    "одеса": "odesa",
}


class TravelPlan(BaseModel):
    city: str = Field(default="lisbon")
    date: str = Field(default="2027-03-11")
    attraction_category: Literal["history", "food"] = "history"
    budget_amount: float = 600.0
    budget_from_currency: Literal["EUR", "USD", "GBP", "UAH"] = "EUR"
    budget_to_currency: Literal["EUR", "USD", "GBP", "UAH"] = "UAH"
    needs_booking: bool = False
    hotel: str = "Lisbon Riverside Hotel"
    hotel_dates: str = "2027-03-11/2027-03-13"
    hotel_cost: float = 420.0
    hotel_currency: Currency = "EUR"


def _heuristic_plan(query: str) -> TravelPlan:
    normalized = query.casefold()
    city = "lisbon"
    for alias, canonical in CITY_ALIASES.items():
        if alias in normalized:
            city = canonical
            break
    date_match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", query)
    currency_match = re.search(r"\b(EUR|USD|GBP|UAH)\b", query.upper())
    budget_amount = 600.0
    budget_phrase = re.search(r"(?:бюджет\w*|budget)\D{0,12}(\d+(?:[.,]\d+)?)", query, re.IGNORECASE)
    if budget_phrase:
        budget_amount = float(budget_phrase.group(1).replace(",", "."))
    elif currency_match:
        near_currency = re.search(r"(\d+(?:[.,]\d+)?)\s*(EUR|USD|GBP|UAH)", query.upper())
        if near_currency:
            budget_amount = float(near_currency.group(1).replace(",", "."))
    if budget_phrase:
        explicit_currency = re.match(r"\s*(EUR|USD|GBP|UAH)\b", query[budget_phrase.end():], re.IGNORECASE)
        budget_from = explicit_currency.group(1).upper() if explicit_currency else "EUR"
    else:
        budget_from = currency_match.group(1) if currency_match else "EUR"
    target = re.search(r"\b(?:у|в|to|into)\s+(EUR|USD|GBP|UAH)\b", query, re.IGNORECASE)
    budget_to = target.group(1).upper() if target else ("UAH" if budget_from != "UAH" else "EUR")
    wants_booking = bool(BOOKING_REQUEST.search(normalized)) and not booking_is_negated(query)
    parsed_date = date_match.group(0) if date_match else "2027-03-11"
    checkout_match = CHECKOUT.search(query)
    date_range = DATE_RANGE.search(query)
    if date_range:
        parsed_date = date_range.group(1)
    if checkout_match and not date_range and checkout_match.group(1) == parsed_date:
        later_dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", query[checkout_match.end():])
        parsed_date = later_dates[0] if later_dates else "2027-03-11"
    checkin = date.fromisoformat(parsed_date)
    checkout = (
        checkout_match.group(1) if checkout_match else
        date_range.group(2) if date_range else
        (checkin + timedelta(days=2)).isoformat()
    )
    hotel_price = re.search(
        r"(?:готель|hotel)[^.!?;,]{0,80}?\b(?:за|коштує|вартістю|for|costs?|at)\s*"
        r"(\d+(?:[.,]\d+)?)\s*(EUR|USD|GBP|UAH)\b", query, re.IGNORECASE,
    )
    hotel_name = "Lisbon Riverside Hotel" if city == "lisbon" else f"{city.title()} Central Hotel"
    return TravelPlan(
        city=city,
        date=parsed_date,
        attraction_category="food" if re.search(r"\b(?:food|гастроном\w*|їж\w*)\b", normalized) else "history",
        budget_amount=budget_amount,
        budget_from_currency=budget_from,
        budget_to_currency=budget_to,
        needs_booking=wants_booking,
        hotel=hotel_name,
        hotel_dates=f"{parsed_date}/{checkout}",
        hotel_cost=float(hotel_price.group(1).replace(",", ".")) if hotel_price else 420.0,
        hotel_currency=hotel_price.group(2).upper() if hotel_price else "EUR",
    )


def expected_calls(plan: dict) -> dict[str, dict]:
    calls = {
        "weather_lookup": {"city": plan["city"], "date": plan["date"]},
        "attraction_search": {"city": plan["city"], "category": plan["attraction_category"]},
        "currency_convert": {
            "amount": plan["budget_amount"], "from_currency": plan["budget_from_currency"],
            "to_currency": plan["budget_to_currency"],
        },
    }
    if plan["needs_booking"]:
        calls["booking_confirm"] = {
            "hotel": plan["hotel"], "dates": plan["hotel_dates"], "total_cost": plan["hotel_cost"],
            "currency": plan["hotel_currency"],
        }
    return calls


def result_matches(name: str, args: dict, result: dict) -> bool:
    if not isinstance(result, dict) or not result or "error" in result:
        return False
    if name in {"weather_lookup", "attraction_search"}:
        if str(result.get("city", "")).casefold() != args["city"].casefold():
            return False
        if name == "weather_lookup":
            return result.get("date") == args["date"] and bool(result.get("condition"))
        places = result.get("places")
        return result.get("category") == args["category"] and isinstance(places, list) and bool(places)
    if name == "currency_convert":
        value = result.get("converted_amount")
        return (
            result.get("amount") == round(args["amount"], 2)
            and result.get("from_currency") == args["from_currency"]
            and result.get("to_currency") == args["to_currency"]
            and type(value) in {int, float} and math.isfinite(value) and value >= 0
        )
    return result.get("status") == "pending_human_approval" and all(
        result.get(key) == value for key, value in {
            **args, "hotel": args["hotel"].strip(), "total_cost": round(args["total_cost"], 2),
        }.items()
    )


def summarize(results: dict, booking: dict | None = None) -> str:
    weather = results["weather_lookup"]
    places = results["attraction_search"]["places"]
    budget = results["currency_convert"]
    fragments = [
        f"Маршрут для {weather['city']} підготовлено.",
        f"Погода на {weather['date']}: {weather['condition']}.",
        f"Атракції: {', '.join(places)}.",
        f"Бюджет: {budget['converted_amount']} {budget['to_currency']}.",
    ]
    if booking:
        fragments.append(f"Бронювання: {booking['status']}.")
    return " ".join(fragments)
