"""Сховище бронювань після HITL-рішення."""

from __future__ import annotations

import fcntl
import json
import os
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

BOOKINGS_FILE = Path(
    os.getenv("TRAVEL_BOOKINGS_FILE", str(Path(__file__).resolve().parent / "bookings.json"))
)
CURRENCIES = {"UAH", "EUR", "USD", "GBP"}


def _read_bookings() -> list[dict[str, Any]]:
    if not BOOKINGS_FILE.exists():
        return []
    raw = json.loads(BOOKINGS_FILE.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Некоректний формат сховища бронювань.")
    return raw


def _write_bookings(bookings: list[dict[str, Any]]) -> None:
    BOOKINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=BOOKINGS_FILE.parent, encoding="utf-8", delete=False) as staged:
        path = Path(staged.name)
        try:
            json.dump(bookings, staged, ensure_ascii=False, indent=2)
            staged.close()
            path.replace(BOOKINGS_FILE)
        finally:
            path.unlink(missing_ok=True)


def validate_booking_fields(hotel: str, dates: str, total_cost: float, currency: str) -> tuple[bool, str]:
    if not isinstance(hotel, str) or not 2 <= len(hotel.strip()) <= 120:
        return False, "Некоректне значення hotel."
    if not isinstance(currency, str) or currency not in CURRENCIES:
        return False, "Непідтримувана валюта готелю."
    if not isinstance(dates, str):
        return False, "dates має бути текстовим діапазоном дат."
    parts = dates.split("/")
    if len(parts) != 2:
        return False, "dates має бути у форматі YYYY-MM-DD/YYYY-MM-DD."
    try:
        check_in = date.fromisoformat(parts[0])
        check_out = date.fromisoformat(parts[1])
    except ValueError:
        return False, "Невірна календарна дата."
    if check_out <= check_in:
        return False, "check_out має бути пізніше за check_in."
    if check_in < date.today():
        return False, "check_in не може бути в минулому."
    if type(total_cost) is bool:
        return False, "total_cost не може бути булевим значенням."
    try:
        cost = float(total_cost)
    except (TypeError, ValueError):
        return False, "total_cost має бути числом."
    if not 0 < cost <= 10_000:
        return False, "total_cost поза межами допустимого діапазону."
    return True, "ok"


def confirm_booking(hotel: str, dates: str, total_cost: float, currency: str) -> dict[str, Any]:
    valid, reason = validate_booking_fields(hotel, dates, total_cost, currency)
    if not valid:
        raise ValueError(reason)

    lockfile = BOOKINGS_FILE.with_suffix(BOOKINGS_FILE.suffix + ".lock")
    lockfile.parent.mkdir(parents=True, exist_ok=True)
    with lockfile.open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        bookings = _read_bookings()
        for existing in bookings:
            if (
                existing.get("hotel") == hotel.strip()
                and existing.get("dates") == dates
                and existing.get("currency") == currency
                and round(float(existing.get("total_cost", 0.0)), 2) == round(float(total_cost), 2)
                and existing.get("status") == "confirmed"
            ):
                return {**existing, "idempotent": True}
        booking = {
            "id": f"BK-{len(bookings) + 1:04d}",
            "hotel": hotel.strip(),
            "dates": dates,
            "currency": currency,
            "total_cost": round(float(total_cost), 2),
            "status": "confirmed",
            "created_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        }
        bookings.append(booking)
        _write_bookings(bookings)
        return booking


def cancel_booking(booking_id: str, reason: str) -> dict[str, Any]:
    if not booking_id.strip():
        raise ValueError("booking_id порожній.")
    lockfile = BOOKINGS_FILE.with_suffix(BOOKINGS_FILE.suffix + ".lock")
    lockfile.parent.mkdir(parents=True, exist_ok=True)
    with lockfile.open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        bookings = _read_bookings()
        for item in bookings:
            if item.get("id") == booking_id:
                old = item.get("status", "unknown")
                item["status"] = "cancelled"
                item["cancel_reason"] = reason
                item["cancelled_at"] = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
                _write_bookings(bookings)
                return {"booking_id": booking_id, "old_status": old, "new_status": "cancelled"}
    raise ValueError(f"Booking {booking_id} not found.")


def list_bookings(traveler: str = "") -> list[dict[str, Any]]:
    # traveler залишено для сумісності з MCP signature; у mock-даних не фільтруємо.
    _ = traveler
    return _read_bookings()

